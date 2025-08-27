from flask import Flask, render_template, request, jsonify
import requests
import json
import math

app = Flask(__name__)

# Groq API configuration
API_KEY = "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"
MODEL = "llama3-8b-8192"

def groq_llm(messages):
    """Call Groq API with the same functionality as the original JavaScript version"""
    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": MODEL,
                "messages": messages,
                "max_tokens": 150,
                "temperature": 0.7
            }
        )
        
        if not response.ok:
            error_data = response.json()
            print(f'API Error: {error_data}')
            raise Exception(f"API Error: {response.status_code} - {error_data.get('error', {}).get('message', 'Unknown error')}")
        
        data = response.json()
        if data.get('choices') and len(data['choices']) > 0 and data['choices'][0].get('message') and data['choices'][0]['message'].get('content'):
            return data['choices'][0]['message']['content'].strip()
        else:
            raise Exception('Invalid response format')
    except Exception as e:
        print(f'LLM Error: {e}')
        return f"[LLM Error: {e}. Using demo mode instead.]"

def limit_prompt(s):
    """Add prompt limiting instructions"""
    return s + ' Respond in at most 2 sentences and address the learner directly. Be brief, direct, and conversational. If responding to a prediction or observation, acknowledge and specifically reference their input.'

APK_QUESTIONS = [
    lambda param: limit_prompt(f"Let's focus only on the pendulum. How do you think the pendulum's {param} affects how it swings? Share a real moment in your life when you saw a pendulum (like a clock, playground swing, or science demo) and how you noticed the {param} made a difference."),
    lambda param: limit_prompt(f"If we ONLY change the {param} of a pendulum, what do you think happens to the way it moves? Please connect your answer only to actual pendulum situations and explain your reasoning."),
    lambda param: limit_prompt(f"Why is the {param} important when we talk about pendulums in real life? Explain using just pendulum examples (no general science).")
]

APK_VALIDATE = lambda param, user_response: limit_prompt(f"Based only on how pendulums work, validate the user's answer: '{user_response}' about the role of {param}. Respond as a tutor, focus ONLY on pendulum examples, and encourage or gently correct.")

CI_NODE = lambda param: limit_prompt(f"Teach what the parameter '{param}' means for pendulums. Define it for a pendulum, explain why it matters, and give only pendulum-specific examples. Keep all parts of your response about pendulums.")

GUIDED_START = lambda param: limit_prompt(f"For a PENDULUM: If you increase or decrease only the {param}, what do you think will happen to how it swings? Please make your prediction just about PENDULUM motion.")

GUIDED_FEEDBACK = lambda param, user_pred, user_sim: limit_prompt(f"The user's pendulum prediction was: '{user_pred}', and in the simulation they saw: '{user_sim}'. Compare these ONLY for a pendulum, summarize the insight, and explain using only pendulum reasoning.")

PARAMETERS = [
    {'key': 'length', 'label': 'length', 'values': [0.5, 2.0]},
    {'key': 'amplitude', 'label': 'amplitude', 'values': [5, 45]},
    {'key': 'gravity', 'label': 'gravity', 'values': [9.81, 1.62]}
]

def get_param_sets(idx):
    # Always two sets: one baseline, one altered for focused param
    if idx == 0: # length
        return [
            {'length': 0.5, 'gravity': 9.81, 'amplitude': 10},
            {'length': 2.0, 'gravity': 9.81, 'amplitude': 10}
        ]
    elif idx == 1: # amplitude
        return [
            {'length': 1, 'gravity': 9.81, 'amplitude': 5},
            {'length': 1, 'gravity': 9.81, 'amplitude': 45}
        ]
    elif idx == 2: # gravity
        return [
            {'length': 1, 'gravity': 9.81, 'amplitude': 30},
            {'length': 1, 'gravity': 1.62, 'amplitude': 30}
        ]
    else:
        return [{}]

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/generate_concepts', methods=['POST'])
def generate_concepts():
    """Return consistently the same three base parameters."""
    # These can be dynamically generated, but for flow stick to core ones.
    concepts = ['Length', 'Amplitude', 'Gravity']
    return jsonify({'concepts': concepts})

@app.route('/api/get_step_response', methods=['POST'])
def get_step_response():
    """
    Respond for each node in the [apk, ci, guided_exploration] workflow for selected parameter.
    Also supports legacy payloads for compatibility with existing frontend code.
    """
    data = request.json
    # Modern (explicit, robust) contract
    node_type = data.get('node_type')
    param_idx = data.get('param_idx')
    user_input = data.get('user_input', '')
    user_prediction = data.get('user_prediction', '')
    user_sim_observation = data.get('user_sim_observation', '')

    # Legacy (step_type/concept/flow_idx) contract support
    step_type = data.get('step_type')
    concept = data.get('concept')
    flow_idx = data.get('flow_idx')
    prediction = data.get('prediction', '')
    observation = data.get('observation', '')
    # Modern path
    if node_type is not None and param_idx is not None:
        param_idx = int(param_idx)
        param_info = PARAMETERS[param_idx]
        param_label = param_info['label']
        # APK phase: one-by-one interactive questions
        if node_type.startswith('apk') and node_type != 'apk_validate':
            q_num = int(node_type.replace('apk', '')) if node_type != 'apk' else 0
            if q_num >= len(APK_QUESTIONS):
                q_num = 0
            prompt = APK_QUESTIONS[q_num](param_label)
            sys = "You are an interactive, encouraging science tutor. Be conversational, elicit thinking, connect only to pendulums."
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': prompt}
            ]
            response_text = groq_llm(messages)
            return jsonify({'response': response_text})
        elif node_type == 'apk_validate':
            prompt = APK_VALIDATE(param_label, user_input)
            sys = "You are an encouraging science tutor. Validate user's prior knowledge and connect to pendulum only."
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': prompt}
            ]
            response_text = groq_llm(messages)
            return jsonify({'response': response_text})
        elif node_type == 'ci':
            prompt = CI_NODE(param_label)
            sys = "You are a physics tutor explaining this parameter as it relates to a pendulum."
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': prompt}
            ]
            response_text = groq_llm(messages)
            return jsonify({'response': response_text})
        elif node_type == 'guided_start':
            prompt = GUIDED_START(param_label)
            sys = "You are a physics tutor prompting for prediction before the pendulum sim."
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': prompt}
            ]
            return jsonify({'response': groq_llm(messages), 'params': get_param_sets(param_idx)})
        elif node_type == 'guided_feedback':
            prompt = GUIDED_FEEDBACK(param_label, user_prediction, user_sim_observation)
            sys = "You are a physics tutor giving formative feedback comparing prediction and simulated result just for this parameter."
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': prompt}
            ]
            response_text = groq_llm(messages)
            return jsonify({'response': response_text})
        else:
            return jsonify({'error': 'Invalid node type'}), 400
    # Legacy support (try to route using old step_spec logic)
    elif step_type is not None and concept is not None:
        # fallback parameter index
        flow_map = {
            0: 0, 1: 1, 2: 2
        }
        flow_idx_eff = flow_idx if flow_idx is not None else 0
        try:
            flow_idx_eff = int(flow_idx_eff)
        except Exception:
            flow_idx_eff = 0
        params = get_param_sets(flow_idx_eff)
        # Concept label
        concept_label = concept.lower() if isinstance(concept, str) else "length"
        # Try emulate old step types
        if step_type in ["variables", "action", "prediction"]:
            # Provide a generic response
            example_prompts = {
                "variables": limit_prompt(f"List the main variables involved in the concept '{concept_label}'. State which is variable and which are held constant."),
                "action": limit_prompt(f"State a clear action that would test the effect of the key variable(s) for '{concept_label}', changing only the relevant variables."),
                "prediction": limit_prompt(f"Prompt the learner to predict the outcome for '{concept_label}'. Acknowledge their prediction and ask for a reason.")
            }
            sys = "You are a physics tutor."
            user_prompt = example_prompts[step_type]
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': user_prompt}
            ]
            response_text = groq_llm(messages)
            return jsonify({'response': response_text})
        elif step_type == "execute":
            user_prompt = limit_prompt(f"Run the pendulum simulation and state what should be observed for '{concept_label}'. The learner's prediction was: \"{prediction}\". Briefly reference their prediction where appropriate. Settings: {json.dumps(params)}")
            sys = "You are a physics tutor."
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': user_prompt}
            ]
            response_text = groq_llm(messages)
            return jsonify({'response': response_text, 'params': params})
        elif step_type == "observe":
            user_prompt = limit_prompt(f"Ask the learner what they actually observed in the simulation for '{concept_label}', and reference their prediction: \"{prediction}\".")
            sys = "You are a physics tutor."
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': user_prompt}
            ]
            response_text = groq_llm(messages)
            return jsonify({'response': response_text})
        elif step_type == "insight":
            user_prompt = limit_prompt(f"Summarize the insight for '{concept_label}', and compare it to the learner's prediction and observation. Their prediction: \"{prediction}\". Their observation: \"{observation}\". Clearly state whether it matched and explain why.")
            sys = "You are a physics tutor."
            messages = [
                {'role': 'system', 'content': sys},
                {'role': 'user', 'content': user_prompt}
            ]
            response_text = groq_llm(messages)
            return jsonify({'response': response_text})
        else:
            return jsonify({'error': 'Invalid step type'}), 400
    else:
        # Nothing useful in payload
        return jsonify({'error': 'Insufficient data: either node_type/param_idx or step_type/concept required.'}), 400

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
