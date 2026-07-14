import os
import time
import yaml
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.distributions import Normal

from gridpulse.core.grid_env import GridPulseEnv

# Hyperparameters
LR = 0.0003
GAMMA = 0.99
GAE_LAMBDA = 0.95
CLIP_PARAM = 0.2
EPOCHS = 4
BATCH_SIZE = 64
MAX_STEPS = 24

class ActorCritic(nn.Module):
    def __init__(self, obs_dim=19, action_dim=1):
        super().__init__()
        self.actor = nn.Sequential(
            nn.Linear(obs_dim, 128),
            nn.Tanh(),
            nn.Linear(128, 128),
            nn.Tanh(),
            nn.Linear(128, action_dim)
        )
        self.critic = nn.Sequential(
            nn.Linear(obs_dim, 128),
            nn.Tanh(),
            nn.Linear(128, 128),
            nn.Tanh(),
            nn.Linear(128, 1)
        )
        self.log_std = nn.Parameter(torch.zeros(action_dim))

    def get_action_and_value(self, x, action=None):
        mean = self.actor(x)
        # Clamp log_std to prevent std from underflowing to 0 or overflowing
        log_std = torch.clamp(self.log_std, min=-20, max=2)
        std = torch.exp(log_std)
        dist = Normal(mean, std)
        if action is None:
            action = dist.sample()
        log_prob = dist.log_prob(action).sum(dim=-1)
        entropy = dist.entropy().sum(dim=-1)
        value = self.critic(x)
        return action, log_prob, entropy, value

def project_action(raw_action, india_mode=False):
    """Sigmoid project raw action to [1.0, 3.0] or [1.0, 1.2] range."""
    # raw_action: torch.Tensor or np.ndarray
    if isinstance(raw_action, torch.Tensor):
        sig = torch.sigmoid(raw_action)
        action_high = 1.2 if india_mode else 3.0
        return 1.0 + (action_high - 1.0) * sig
    else:
        sig = 1.0 / (1.0 + np.exp(-raw_action))
        action_high = 1.2 if india_mode else 3.0
        return 1.0 + (action_high - 1.0) * sig

def train_mappo(episodes=20, india_mode=False, checkpoint_dir="checkpoints"):
    env_config = {
        "manager_mode": "deterministic",
        "india_mode": india_mode,
        "phase": "D"
    }
    env = GridPulseEnv(env_config=env_config)
    
    # 8 agents, 19 obs features, 1 action dimension
    agent_names = env.agents
    n_agents = len(agent_names)
    
    model = ActorCritic(obs_dim=19, action_dim=1)
    optimizer = optim.Adam(model.parameters(), lr=LR)
    
    print(f"Starting MAPPO training on {n_agents} agents cooperative environment...")
    print(f"India Mode: {india_mode} | Episodes: {episodes}")
    
    for ep in range(episodes):
        obs_dict, infos_dict = env.reset()
        
        # Lists to store trajectory data
        obs_list = []
        actions_list = []
        log_probs_list = []
        rewards_list = []
        values_list = []
        dones_list = []
        
        episode_reward = 0.0
        
        for step in range(MAX_STEPS):
            # Format observations to tensor
            obs_batch = []
            for agent in agent_names:
                obs_batch.append(obs_dict[agent])
            obs_tensor = torch.tensor(np.array(obs_batch), dtype=torch.float32)
            
            if torch.isnan(obs_tensor).any():
                print(f"NAN detected in obs_tensor at step {step} of episode {ep}!")
                for agent_idx, agent in enumerate(agent_names):
                    print(agent, obs_dict[agent])
                raise ValueError("obs_tensor has nan")
            
            with torch.no_grad():
                raw_actions, log_probs, _, values = model.get_action_and_value(obs_tensor)
            
            if torch.isnan(raw_actions).any():
                print(f"NAN detected in raw_actions at step {step} of episode {ep}!")
                print("raw_actions:", raw_actions)
                print("model state dict:", model.state_dict())
                raise ValueError("raw_actions has nan")
            
            # Map raw actions to multipliers
            multipliers = project_action(raw_actions.numpy(), india_mode=india_mode)
            
            step_actions = {
                agent_names[i]: np.array([multipliers[i][0]], dtype=np.float32)
                for i in range(n_agents)
            }
            
            next_obs_dict, step_rewards, terminations, truncations, step_infos = env.step(step_actions)
            
            # Store transition
            obs_list.append(obs_tensor.numpy())
            actions_list.append(raw_actions.numpy())
            log_probs_list.append(log_probs.numpy())
            
            # Cooperative reward is same for all agents
            reward_val = step_rewards[agent_names[0]]
            # Scale and clip reward to stabilize value network gradients
            reward_val = np.clip(reward_val / 100.0, -10.0, 10.0)
            rewards_list.append(np.full(n_agents, reward_val))
            values_list.append(values.squeeze(-1).numpy())
            
            # check if episode ended
            done_val = terminations[agent_names[0]] or truncations[agent_names[0]]
            dones_list.append(np.full(n_agents, done_val))
            
            obs_dict = next_obs_dict
            episode_reward += reward_val
            
            if done_val:
                break
                
        # Run PPO training step using collected trajectories
        # Convert lists to numpy arrays
        obs_arr = np.array(obs_list)          # (T, N, Obs)
        actions_arr = np.array(actions_list)  # (T, N, Act)
        log_probs_arr = np.array(log_probs_list) # (T, N)
        rewards_arr = np.array(rewards_list)  # (T, N)
        values_arr = np.array(values_list)    # (T, N)
        dones_arr = np.array(dones_list)      # (T, N)
        
        # Calculate returns and advantages using GAE
        T = len(obs_list)
        returns = np.zeros_like(rewards_arr)
        advantages = np.zeros_like(rewards_arr)
        
        # Bootstrap last value
        next_value = np.zeros(n_agents) # if done, next value is 0
        last_gae_lam = 0.0
        
        for t in reversed(range(T)):
            next_non_terminal = 1.0 - dones_arr[t]
            if t == T - 1:
                delta = rewards_arr[t] + GAMMA * next_value * next_non_terminal - values_arr[t]
                advantages[t] = last_gae_lam = delta + GAMMA * GAE_LAMBDA * next_non_terminal * last_gae_lam
            else:
                delta = rewards_arr[t] + GAMMA * values_arr[t+1] * next_non_terminal - values_arr[t]
                advantages[t] = last_gae_lam = delta + GAMMA * GAE_LAMBDA * next_non_terminal * last_gae_lam
            returns[t] = advantages[t] + values_arr[t]
            
        # Flatten all trajectories to batch format (T*N, dim)
        b_obs = torch.tensor(obs_arr.reshape(-1, 19), dtype=torch.float32)
        b_actions = torch.tensor(actions_arr.reshape(-1, 1), dtype=torch.float32)
        b_log_probs = torch.tensor(log_probs_arr.flatten(), dtype=torch.float32)
        b_advantages = torch.tensor(advantages.flatten(), dtype=torch.float32)
        b_returns = torch.tensor(returns.flatten(), dtype=torch.float32)
        
        # Normalize advantages
        b_advantages = (b_advantages - b_advantages.mean()) / (b_advantages.std() + 1e-8)
        
        # Train policy and value networks
        batch_size = min(BATCH_SIZE, len(b_obs))
        indices = np.arange(len(b_obs))
        
        for epoch in range(EPOCHS):
            np.random.shuffle(indices)
            for start in range(0, len(b_obs), batch_size):
                end = start + batch_size
                mb_idx = indices[start:end]
                
                _, new_log_prob, entropy, new_value = model.get_action_and_value(b_obs[mb_idx], b_actions[mb_idx])
                
                # PPO loss
                ratio = torch.exp(new_log_prob - b_log_probs[mb_idx])
                surr1 = ratio * b_advantages[mb_idx]
                surr2 = torch.clamp(ratio, 1.0 - CLIP_PARAM, 1.0 + CLIP_PARAM) * b_advantages[mb_idx]
                policy_loss = -torch.min(surr1, surr2).mean()
                
                # Value loss
                value_loss = 0.5 * ((new_value.squeeze(-1) - b_returns[mb_idx]) ** 2).mean()
                
                # Entropy loss
                entropy_loss = -entropy.mean()
                
                # Total loss
                loss = policy_loss + 0.5 * value_loss + 0.01 * entropy_loss
                
                if torch.isnan(loss) or torch.isinf(loss):
                    print("Loss is NAN or INF!")
                    print("policy_loss:", policy_loss)
                    print("value_loss:", value_loss)
                    print("entropy_loss:", entropy_loss)
                    raise ValueError("Loss has nan/inf")
                
                optimizer.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                optimizer.step()
                
        print(f"Episode {ep+1}/{episodes} | Return: {episode_reward:.2f} | Mean Multiplier: {env.metrics['mean_tariff_multiplier']:.2f}")
        
    # Save checkpoint
    os.makedirs(checkpoint_dir, exist_ok=True)
    checkpoint_path = os.path.join(checkpoint_dir, "mappo_model.pt")
    torch.save(model.state_dict(), checkpoint_path)
    print(f"Training complete. Checkpoint saved to: {checkpoint_path}")

if __name__ == "__main__":
    train_mappo(episodes=20, india_mode=False)
