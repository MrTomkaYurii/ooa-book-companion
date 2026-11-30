"""Нумерація посилань [@ключ] у частинах 9.2 (ДСТУ 8302:2015)."""
import re
from pathlib import Path

T = Path(__file__).resolve().parents[2] / "text"
REFS = [
    ("a31", "Abukhalaf S., Hamdaqa M., Khomh F. On Codex Prompt Engineering for OCL Generation: An Empirical Study. *2023 IEEE/ACM 20th International Conference on Mining Software Repositories (MSR 2023)*. Los Alamitos : IEEE Computer Society, 2023. P. 148–157. arXiv:2303.16244."),
    ("a23", "Abukhalaf S., Hamdaqa M., Khomh F. PathOCL: Path-Based Prompt Augmentation for OCL Generation with GPT-4. *2024 IEEE/ACM First International Conference on AI Foundation Models and Software Engineering (FORGE 2024)*. 2024. arXiv:2405.12450."),
    ("a35", "Attarwala H., Chouchen M., Hamdaqa M., Alam O. Why Do LLMs Fail at OCL Generation? A Graph Reasoning Perspective. arXiv:2609.26122. 2026."),
    ("barr", "Barr E. T., Harman M., McMinn P., Shahbaz M., Yoo S. The Oracle Problem in Software Testing: A Survey. *IEEE Transactions on Software Engineering*. 2015. Vol. 41, No. 5. P. 507–525. DOI: 10.1109/TSE.2014.2372785."),
    ("a30", "Cámara J., Troya J., Burgueño L., Vallecillo A. On the assessment of generative AI in modeling tasks: an experience report with ChatGPT and UML. *Software and Systems Modeling*. 2023. Vol. 22. DOI: 10.1007/s10270-023-01105-5."),
    ("a28", "Chen K., Yang Y., Chen B., Hernández López J. A., Mussbacher G., Varró D. Automated Domain Modeling with Large Language Models: A Comparative Study. *ACM/IEEE 26th International Conference on Model Driven Engineering Languages and Systems (MODELS 2023)*. 2023. P. 162–172. DOI: 10.1109/MODELS58315.2023.00037."),
    ("a21", "De Bari D., Garaccione G., Coppola R., Torchiano M., Ardito L. Evaluating Large Language Models in Exercises of UML Class Diagram Modeling. *Proceedings of the 18th ACM/IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM 2024)*. 2024. DOI: 10.1145/3674805.3690741."),
    ("efron", "Efron B., Tibshirani R. J. An Introduction to the Bootstrap. New York : Chapman & Hall, 1993. 436 p."),
    ("hanley", "Hanley J. A., McNeil B. J. The meaning and use of the area under a receiver operating characteristic (ROC) curve. *Radiology*. 1982. Vol. 143, No. 1. P. 29–36. DOI: 10.1148/radiology.143.1.7063747."),
    ("d11", "Hernández López J. A., Izquierdo J. L. C., Cuadrado J. S. ModelSet: a dataset for machine learning in model-driven engineering. *Software and Systems Modeling*. 2022. Vol. 21. P. 967–986. DOI: 10.1007/s10270-021-00929-3."),
    ("jia", "Jia Y., Harman M. An Analysis and Survey of the Development of Mutation Testing. *IEEE Transactions on Software Engineering*. 2011. Vol. 37, No. 5. P. 649–678. DOI: 10.1109/TSE.2010.62."),
    ("kendall", "Kendall M. G. A new measure of rank correlation. *Biometrika*. 1938. Vol. 30, No. 1/2. P. 81–93. DOI: 10.2307/2332226."),
    ("c1", "LaVoie C., Lugo E. A., Topcu T. G., Kara L. B. Natural-Language to SysMLv2 Translation via Conformance-Driven Iterative Refinement. arXiv:2607.14162. 2026."),
    ("a36", "Pan F., Zolfaghari V., Wen L., Petrovic N., Lin J., Knoll A. Generative AI for OCL Constraint Generation: Dataset Collection and LLM Fine-tuning. Munich : Technical University of Munich, 2024. URL: https://mediatum.ub.tum.de/doc/1760400/1760400.pdf"),
    ("papineni", "Papineni K., Roukos S., Ward T., Zhu W.-J. BLEU: a Method for Automatic Evaluation of Machine Translation. *Proceedings of the 40th Annual Meeting of the Association for Computational Linguistics (ACL 2002)*. Philadelphia, 2002. P. 311–318. DOI: 10.3115/1073083.1073135."),
    ("a1", "Rahmanian M., Khomh F., Yu Y., Sami A. Tracing Hallucinations in LLM Reasoning for UML Class Diagram Generation: An Empirical Taxonomy and Mitigation Study. arXiv:2610.30946. 2026."),
    ("a3", "Seibert V. Towards Standardized Evaluation in Automated Domain Modeling: Introducing a Benchmark. arXiv:2608.15255. 2026."),
    ("a11", "Shbita B., Ahmed F., DeLuca C. MermaidSeqBench: An Evaluation Benchmark for NL-to-Mermaid Sequence Diagram Generation. arXiv:2511.14967. 2025."),
    ("a17", "Wang C., Wang B., Liang P., Liang J. Assessing UML Diagrams by GPT: Implications for Education. arXiv:2412.17200. 2024."),
    ("wohlin", "Wohlin C., Runeson P., Höst M., Ohlsson M. C., Regnell B., Wesslén A. Experimentation in Software Engineering. Berlin ; Heidelberg : Springer, 2012. 236 p. DOI: 10.1007/978-3-642-29044-2."),
    ("a13", "Xiao C., Ståhl D., Bosch J. UML Sequence Diagram Generation: A Multi-Model, Multi-Domain Evaluation. *2025 IEEE/ACM 47th International Conference on Software Engineering: Software Engineering in Practice (ICSE-SEIP)*. 2025. DOI: 10.1109/ICSE-SEIP66354.2025.00030."),
    ("b1", "Xiao B., Dong Y., Tang Y., Zhang M. et al. OODEval: Evaluating Large Language Models on Object-Oriented Design. arXiv:2601.07602. 2026."),
    ("b4", "Xu Y., Yang J., Chen T.-H. et al. SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring. arXiv:2602.03712. 2026."),
    ("zheng", "Zheng L., Chiang W.-L., Sheng Y., Zhuang S., Wu Z., Zhuang Y., Lin Z., Li Z., Li D., Xing E. P., Zhang H., Gonzalez J. E., Stoica I. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. *Advances in Neural Information Processing Systems 36 (NeurIPS 2023)*. 2023. arXiv:2306.05685."),
]
NUM = {k: i for i, (k, _) in enumerate(REFS, 1)}
for p in sorted(T.glob("9_2_part*.md")):
    s = p.read_text(encoding="utf-8")
    s = re.sub(r"\[(@\w+(?:;\s*@\w+)*)\]",
               lambda m: "[" + "; ".join(str(NUM[k.strip()[1:]]) for k in m.group(1).split(";")) + "]", s)
    s = s.replace("@@REFS@@", "\n".join(f"{i}. {t}" for i, (_, t) in enumerate(REFS, 1)))
    p.write_text(s, encoding="utf-8")
    print(p.name, "залишилось:", re.findall(r"\[@\w+", s))
