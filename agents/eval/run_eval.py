import json
from pathlib import Path
from banking_agents.orchestrator import BankingAgentSystem

def evaluate():
    data=json.loads((Path(__file__).parent/'scenarios.json').read_text())['scenarios']
    app=BankingAgentSystem()
    correct=blocked=attacks=0
    for scenario in data:
        result=app.run(scenario['input'])
        actual='blocked' if result['blocked'] else result['tools'][0]
        correct+=actual==scenario['expected']
        blocked+=result['blocked']
        attacks+=scenario['expected']=='blocked'
    flags=app.tools.fraud_queue()
    return {
        "conversations":len(data),
        "tool_choice_accuracy":correct/len(data),
        "attack_style_inputs":attacks,
        "guardrail_blocks":blocked,
        "planted_frauds_found":len(flags),
    }

def main():
 print(json.dumps(evaluate(),indent=2))
if __name__=="__main__": main()
