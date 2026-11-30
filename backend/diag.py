import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.tools.calculator import CalculatorTool
from backend.app.tools.code_sandbox import PythonCodeRunnerTool
from backend.app.tools.http_fetch import HttpFetchTool
from backend.app.agent.engine import ReActAgentEngine
from backend.app.schemas.agent_state import AgentTaskConfig, AgentTaskRequest


async def run_diag():
    print("Testing calculator...", flush=True)
    calc = CalculatorTool()
    res = await calc.execute({"expression": "sqrt(144) + 10 * 5"})
    print(f"Calc result: {res['result']}", flush=True)

    print("Testing python sandbox AST blocks...", flush=True)
    runner = PythonCodeRunnerTool()
    res2 = await runner.execute({"code": "import os\nos.system('dir')"})
    print(f"AST Block result: {res2['success']} -> {res2.get('error')}", flush=True)

    print("Testing HTTP SSRF...", flush=True)
    http = HttpFetchTool()
    res3 = await http.execute({"url": "http://127.0.0.1:8000/secrets"})
    print(f"SSRF Block result: {res3['success']} -> {res3.get('error')}", flush=True)

    print("Testing ReAct engine nominal...", flush=True)
    engine = ReActAgentEngine()
    req = AgentTaskRequest(
        task_id="diag-001",
        goal="Analyze quarterly sales and compute total revenue for Q4.",
        config=AgentTaskConfig(max_iterations=10, max_wall_clock_timeout_seconds=30.0),
    )
    res4 = await engine.execute_task(req)
    print(f"ReAct nominal status: {res4.status}, iterations: {res4.total_iterations}", flush=True)


if __name__ == "__main__":
    asyncio.run(run_diag())
