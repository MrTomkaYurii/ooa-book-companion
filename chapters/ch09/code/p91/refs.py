"""Нумерація посилань [@ключ] у частинах 9.1 (ДСТУ 8302:2015)."""
import re
from pathlib import Path

T = Path(__file__).resolve().parents[2] / "text"
REFS = [
    ("c2", "Al-Shami H., Malik R., Ala-Laurinaho R., Vepsäläinen J., Viitala R. Automated Semantic Fault Localization in SysML v2: A Human-in-the-Loop Framework Using Knowledge-Graph Augmented LLMs. arXiv:2606.23395. 2026."),
    ("a35", "Attarwala H., Chouchen M., Hamdaqa M., Alam O. Why Do LLMs Fail at OCL Generation? A Graph Reasoning Perspective. arXiv:2609.26122. 2026."),
    ("a19", "Ben Chaaben M., Burgueño L., David I., Sahraoui H. On the Utility of Domain Modeling Assistance with Large Language Models. arXiv:2410.12577. 2024."),
    ("c6", "Bouamra Y., Yun B., Poisson A., Armetta F. SysTemp: A Multi-Agent System for Template-Based Generation of SysML v2. arXiv:2506.21608. 2025."),
    ("a34", "Chechik M., Combemale B., Gray J., Rumpe B. Agentic AI in the next frontier of model-based software engineering: the arrival of AI-hyper-agile software engineering methods? *Software and Systems Modeling*. 2026. DOI: 10.1007/s10270-026-01362-0."),
    ("a28", "Chen K., Yang Y., Chen B., Hernández López J. A., Mussbacher G., Varró D. Automated Domain Modeling with Large Language Models: A Comparative Study. *ACM/IEEE 26th International Conference on Model Driven Engineering Languages and Systems (MODELS 2023)*. 2023. P. 162–172. DOI: 10.1109/MODELS58315.2023.00037."),
    ("a18", "Chen R., Shen J., He X. A Model Is Not Built By A Single Prompt: LLM-Based Domain Modeling With Question Decomposition. arXiv:2410.09854. 2024."),
    ("a9", "Chou C. Y., Aydemir F. B., Dalpiaz F. A Comparative Study of Large and Small Language Models for Domain Model Extraction. *Requirements Engineering: Foundation for Software Quality (REFSQ 2026)*. 2026."),
    ("a20", "Di Rocco J., Di Ruscio D., Di Sipio C., Nguyen P. T., Rubei R. On the use of Large Language Models in Model-Driven Engineering. arXiv:2410.17370. 2024."),
    ("a10", "Giannouris P., Ananiadou S. NOMAD: A Multi-Agent LLM System for UML Class Diagram Generation from Natural Language Requirements. arXiv:2511.22409. 2025. DOI: 10.5220/0014301900004058."),
    ("c1", "LaVoie C., Lugo E. A., Topcu T. G., Kara L. B. Natural-Language to SysMLv2 Translation via Conformance-Driven Iterative Refinement. arXiv:2607.14162. 2026."),
    ("a2", "Liang J., Liang P., Wang C. UML Class Diagram Evaluation and Repair Strategies based on LLMs. arXiv:2608.28800. 2026."),
    ("c3", "Liu Y., Hou J., Zhang H., Lu Z. MAS4SysML: A Multi-Agent Framework for SysML v2 Model Generation from Natural Language. *Journal of Visualized Experiments (JoVE)*. 2026. DOI: 10.3791/70395."),
    ("d11", "López J. A. H., Izquierdo J. L. C., Cuadrado J. S. ModelSet: a dataset for machine learning in model-driven engineering. *Software and Systems Modeling*. 2022. DOI: 10.1007/s10270-021-00929-3."),
    ("a16", "Mazur L., Petrovic N., Miranda J. P., Radermacher A. et al. Querying Large Automotive Software Models: Agentic vs. Direct LLM Approaches. arXiv:2506.13171. 2025."),
    ("a1", "Rahmanian M., Khomh F., Yu Y., Sami A. Tracing Hallucinations in LLM Reasoning for UML Class Diagram Generation: An Empirical Taxonomy and Mitigation Study. arXiv:2610.30946. 2026."),
    ("a3", "Seibert V. Towards Standardized Evaluation in Automated Domain Modeling: Introducing a Benchmark. arXiv:2608.15255. 2026."),
    ("a22", "Tinnes C., Welter A., Apel S. Software Model Evolution with Large Language Models: Experiments on Simulated, Public, and Industrial Datasets. *Proceedings of the 47th International Conference on Software Engineering (ICSE 2025)*. 2025. DOI: 10.1109/ICSE55347.2025.00112."),
    ("a4", "Văduva A., Andreescu A., Oprea S., Bâra A. Code2UML: Agentic LLMs with context engineering for scalable software visualization. arXiv:2605.24453. 2026."),
    ("a24", "Wang B., Wang C., Liang P., Li B., Zeng C. How LLMs Aid in UML Modeling: An Exploratory Study with Novice Analysts. arXiv:2404.17739. 2024."),
    ("b1", "Xiao B., Dong Y., Tang Y., Zhang M. et al. OODEval: Evaluating Large Language Models on Object-Oriented Design. arXiv:2601.07602. 2026."),
    ("b10", "Zhang Z., Wen E., Tempero E. Can LLMs Produce Better Object-Oriented Designs than Human-Involved Development? arXiv:2605.19901. 2026."),
]
NUM = {k: i for i, (k, _) in enumerate(REFS, 1)}
for p in sorted(T.glob("9_1_part*.md")):
    s = p.read_text(encoding="utf-8")
    s = re.sub(r"\[(@\w+(?:;\s*@\w+)*)\]",
               lambda m: "[" + "; ".join(str(NUM[k.strip()[1:]]) for k in m.group(1).split(";")) + "]", s)
    s = s.replace("@@REFS@@", "\n".join(f"{i}. {t}" for i, (_, t) in enumerate(REFS, 1)))
    p.write_text(s, encoding="utf-8")
    print(p.name, "залишилось:", re.findall(r"\[@\w+", s))
