from codex_tasks.orchestrator_agent import decide_action
cases = [
  ("open calculator", "open_application"),
  ("create a folder ~/Desktop/Notes2025", "run_command"),
  ("open https://github.com", "open_url"),
  ("what is 2+2", "respond")
]
for utter, expect in cases:
    plan=decide_action(utter)
    assert plan.get("action")==expect
print("OK: planning sanity")
