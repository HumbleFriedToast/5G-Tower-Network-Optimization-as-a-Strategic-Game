import numpy as np
from itertools import combinations


def compute_path_loss(frequency_ghz, distance_meters):
    wavelength = 3e8 / (frequency_ghz * 1e9)
    path_loss = (wavelength / (4 * np.pi * distance_meters)) ** 2
    return path_loss


def compute_interference(tower_id, towers_config, channel):
    interference = 0.0
    for other_id, other_config in towers_config.items():
        if other_id != tower_id and other_config['channel'] == channel:
            distance = np.linalg.norm(
                np.array(towers_config[tower_id]['position']) - 
                np.array(other_config['position'])
            )
            path_loss = compute_path_loss(2.0, max(distance, 10))
            interference += other_config['power'] * path_loss
    return interference


def compute_sinr(power, channel_gain, interference, noise):
    numerator = power * channel_gain
    denominator = interference + noise
    if denominator <= 0:
        return 0
    return numerator / denominator


def compute_shannon_capacity(bandwidth, sinr):
    if sinr <= 0:
        return 0
    return bandwidth * np.log2(1 + sinr)


def compute_tower_utility(tower_id, towers_config, alpha=1.0, beta=0.1, gamma=0.05):
    tower = towers_config[tower_id]
    power = tower['power']
    bandwidth = tower['bandwidth']
    channel = tower['channel']
    position = tower['position']
    
    channel_gain = compute_path_loss(2.0, 500)
    interference = compute_interference(tower_id, towers_config, channel)
    noise = 1e-10
    
    sinr = compute_sinr(power, channel_gain, interference, noise)
    capacity = compute_shannon_capacity(bandwidth, sinr)
    
    energy = 0.5 * power + 1.0
    
    utility = alpha * capacity - beta * interference - gamma * energy
    return utility


def compute_network_utility(towers_config, alpha=1.0, beta=0.1, gamma=0.05):
    total_utility = 0.0
    for tower_id in towers_config:
        total_utility += compute_tower_utility(tower_id, towers_config, alpha, beta, gamma)
    return total_utility


def get_best_response(tower_id, towers_config, strategy_space, alpha=1.0, beta=0.1, gamma=0.05):
    best_strategy = None
    best_utility = -np.inf
    
    for strategy in strategy_space:
        test_config = {k: v.copy() if isinstance(v, dict) else v for k, v in towers_config.items()}
        test_config[tower_id]['power'] = strategy[0]
        test_config[tower_id]['bandwidth'] = strategy[1]
        test_config[tower_id]['channel'] = strategy[2]
        
        utility = compute_tower_utility(tower_id, test_config, alpha, beta, gamma)
        
        if utility > best_utility:
            best_utility = utility
            best_strategy = strategy
    
    return best_strategy, best_utility


def best_response_dynamics(towers_config, strategy_space, max_iterations=50, tolerance=1e-3, 
                          alpha=1.0, beta=0.1, gamma=0.05):
    current_state = {k: v.copy() if isinstance(v, dict) else v for k, v in towers_config.items()}
    
    for iteration in range(max_iterations):
        gains = {}
        best_responses = {}
        
        for tower_id in current_state:
            best_strategy, best_utility = get_best_response(tower_id, current_state, strategy_space, alpha, beta, gamma)
            current_utility = compute_tower_utility(tower_id, current_state, alpha, beta, gamma)
            
            gain = best_utility - current_utility
            gains[tower_id] = gain
            best_responses[tower_id] = best_strategy
        
        max_gain = max(gains.values()) if gains else 0
        
        if max_gain <= tolerance:
            return current_state, iteration
        
        best_tower = max(gains, key=gains.get)
        current_state[best_tower]['power'] = best_responses[best_tower][0]
        current_state[best_tower]['bandwidth'] = best_responses[best_tower][1]
        current_state[best_tower]['channel'] = best_responses[best_tower][2]
    
    return current_state, max_iterations


def generate_strategy_space(power_levels, bandwidth_levels, channels):
    strategy_space = []
    for power in power_levels:
        for bandwidth in bandwidth_levels:
            for channel in channels:
                strategy_space.append((power, bandwidth, channel))
    return strategy_space


def generate_weight_vectors(num_towers, num_weights):
    weight_vectors = []
    
    if num_towers == 2:
        for i in range(num_weights + 1):
            w1 = i / num_weights
            w2 = 1 - w1
            weight_vectors.append(np.array([w1, w2]))
    elif num_towers == 3:
        for i in range(num_weights + 1):
            for j in range(num_weights + 1 - i):
                w1 = i / num_weights
                w2 = j / num_weights
                w3 = 1 - w1 - w2
                if w3 >= 0:
                    weight_vectors.append(np.array([w1, w2, w3]))
    else:
        for i in range(num_weights):
            weights = np.random.dirichlet(np.ones(num_towers))
            weight_vectors.append(weights)
    
    return weight_vectors


def evaluate_weighted_utility(towers_config, weights, alpha=1.0, beta=0.1, gamma=0.05):
    tower_ids = sorted(towers_config.keys())
    total_weighted_utility = 0.0
    
    for idx, tower_id in enumerate(tower_ids):
        if idx < len(weights):
            tower_utility = compute_tower_utility(tower_id, towers_config, alpha, beta, gamma)
            total_weighted_utility += weights[idx] * tower_utility
    
    return total_weighted_utility


def weighted_scalarization(towers_config, strategy_space, num_weights=5, alpha=1.0, beta=0.1, gamma=0.05):
    tower_ids = sorted(towers_config.keys())
    num_towers = len(tower_ids)
    weight_vectors = generate_weight_vectors(num_towers, num_weights)
    
    frontier = []
    
    for weights in weight_vectors:
        best_profile = None
        best_weighted_value = -np.inf
        
        for strategy_combo in combinations(strategy_space, num_towers):
            test_config = {k: v.copy() if isinstance(v, dict) else v for k, v in towers_config.items()}
            
            for idx, tower_id in enumerate(tower_ids):
                if idx < len(strategy_combo):
                    test_config[tower_id]['power'] = strategy_combo[idx][0]
                    test_config[tower_id]['bandwidth'] = strategy_combo[idx][1]
                    test_config[tower_id]['channel'] = strategy_combo[idx][2]
            
            weighted_value = evaluate_weighted_utility(test_config, weights, alpha, beta, gamma)
            
            if weighted_value > best_weighted_value:
                best_weighted_value = weighted_value
                best_profile = test_config
        
        if best_profile:
            utilities = [compute_tower_utility(tower_id, best_profile, alpha, beta, gamma) 
                        for tower_id in tower_ids]
            
            is_dominated = False
            for existing_utilities, _ in frontier:
                if all(existing_utilities[i] >= utilities[i] for i in range(len(utilities))) and \
                   any(existing_utilities[i] > utilities[i] for i in range(len(utilities))):
                    is_dominated = True
                    break
            
            if not is_dominated:
                frontier.append((utilities, best_profile))
    
    return frontier


def compute_coverage_ratio(towers_config, users_positions, sinr_threshold=5.0):
    covered_count = 0
    
    for user_pos in users_positions:
        best_sinr = 0
        
        for tower_id, tower in towers_config.items():
            tower_pos = tower['position']
            distance = np.linalg.norm(np.array(user_pos) - np.array(tower_pos))
            
            channel_gain = compute_path_loss(2.0, max(distance, 10))
            interference = compute_interference(tower_id, towers_config, tower['channel'])
            noise = 1e-10
            
            sinr = compute_sinr(tower['power'], channel_gain, interference, noise)
            best_sinr = max(best_sinr, sinr)
        
        if best_sinr >= sinr_threshold:
            covered_count += 1
    
    coverage_ratio = covered_count / len(users_positions) if users_positions else 0
    return coverage_ratio


def compute_mean_interference(towers_config):
    total_interference = 0.0
    count = 0
    
    for tower_id in towers_config:
        interference = compute_interference(tower_id, towers_config, towers_config[tower_id]['channel'])
        total_interference += interference
        count += 1
    
    return total_interference / count if count > 0 else 0


def analyze_strategy_dominance(tower_id, towers_config, strategy_space, alpha=1.0, beta=0.1, gamma=0.05):
    dominant_strategies = []
    
    for candidate_strategy in strategy_space:
        is_dominant = True
        
        for comparison_strategy in strategy_space:
            if candidate_strategy == comparison_strategy:
                continue
            
            candidate_utility = get_best_response(tower_id, towers_config, [candidate_strategy], alpha, beta, gamma)[1]
            comparison_utility = get_best_response(tower_id, towers_config, [comparison_strategy], alpha, beta, gamma)[1]
            
            if comparison_utility > candidate_utility:
                is_dominant = False
                break
        
        if is_dominant:
            dominant_strategies.append(candidate_strategy)
    
    return dominant_strategies


def find_pareto_efficient_profiles(profiles):
    efficient = []
    
    for profile in profiles:
        is_efficient = True
        
        for other_profile in profiles:
            if profile == other_profile:
                continue
            
            profile_utilities = [profile[tower_id]['utility'] for tower_id in profile]
            other_utilities = [other_profile[tower_id]['utility'] for tower_id in other_profile]
            
            if all(other_utilities[i] >= profile_utilities[i] for i in range(len(profile_utilities))) and \
               any(other_utilities[i] > profile_utilities[i] for i in range(len(profile_utilities))):
                is_efficient = False
                break
        
        if is_efficient:
            efficient.append(profile)
    
    return efficient


def compute_nash_distance(current_state, previous_state):
    distance = 0.0
    
    for tower_id in current_state:
        curr_power = current_state[tower_id]['power']
        prev_power = previous_state[tower_id]['power']
        distance += (curr_power - prev_power) ** 2
    
    return np.sqrt(distance)


def simulate_best_response_trace(towers_config, strategy_space, max_iterations=20, alpha=1.0, beta=0.1, gamma=0.05):
    trace = [towers_config.copy()]
    current_state = {k: v.copy() if isinstance(v, dict) else v for k, v in towers_config.items()}
    
    for iteration in range(max_iterations):
        next_state = {k: v.copy() if isinstance(v, dict) else v for k, v in current_state.items()}
        
        best_gain = 0
        best_tower = None
        best_strategy = None
        
        for tower_id in current_state:
            strategy, utility = get_best_response(tower_id, current_state, strategy_space, alpha, beta, gamma)
            current_utility = compute_tower_utility(tower_id, current_state, alpha, beta, gamma)
            gain = utility - current_utility
            
            if gain > best_gain:
                best_gain = gain
                best_tower = tower_id
                best_strategy = strategy
        
        if best_tower and best_strategy:
            next_state[best_tower]['power'] = best_strategy[0]
            next_state[best_tower]['bandwidth'] = best_strategy[1]
            next_state[best_tower]['channel'] = best_strategy[2]
            trace.append(next_state)
            current_state = next_state
        
        if best_gain <= 1e-3:
            break
    
    return trace
