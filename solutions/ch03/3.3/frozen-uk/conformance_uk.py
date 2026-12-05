"""Заморожена копія model_cell із завдання 3.3 для досліду з LLM (український текст), використовує llm_sm.py."""
import sm_exec_uk as sm_exec


def model_cell(trans, behav, state, event):
    log = []
    m = sm_exec.Machine(trans, behav, lambda t, s: log.append(s))
    m.state = state
    m.put(1, event)
    m.step()
    if any("ВІДКЛАДЕНО" in x for x in log):
        return "відкладено", state
    if any("ВІДКИНУТО" in x for x in log):
        return "відкинуто", state
    return "перехід", m.state
