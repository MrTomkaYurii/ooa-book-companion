"""Нумерація посилань [@ключ] у частинах 8.3 за алфавітним списком джерел (ДСТУ 8302:2015)."""
import re
from pathlib import Path

T = Path(__file__).resolve().parents[2] / "text"
REFS = [
    ("c2", "Al-Shami H., Malik R., Ala-Laurinaho R., Vepsäläinen J., Viitala R. Automated Semantic Fault Localization in SysML v2: A Human-in-the-Loop Framework Using Knowledge-Graph Augmented LLMs. arXiv:2606.23395. 2026."),
    ("d9", "Barriga A., Heldal R., Rutle A., Iovino L. PARMOREL: a framework for customizable model repair. *Software and Systems Modeling*. 2022. Vol. 21. P. 1739–1762. DOI: 10.1007/s10270-022-01005-0."),
    ("b9", "Cordeiro J., Noei S., Zou Y. An Empirical Study on the Code Refactoring Capability of Large Language Models. arXiv:2411.02320. 2024."),
    ("evans", "Evans E. Domain-Driven Design: Tackling Complexity in the Heart of Software. Boston : Addison-Wesley, 2003. 529 p."),
    ("finkelstein", "Finkelstein A. C. W., Gabbay D., Hunter A., Kramer J., Nuseibeh B. Inconsistency handling in multiperspective specifications. *IEEE Transactions on Software Engineering*. 1994. Vol. 20, No. 8. P. 569–578. DOI: 10.1109/32.310667."),
    ("fowler", "Fowler M. Patterns of Enterprise Application Architecture. Boston : Addison-Wesley, 2002. 533 p."),
    ("fowlerref", "Fowler M. Refactoring: Improving the Design of Existing Code. 2nd ed. Boston : Addison-Wesley, 2018. 448 p."),
    ("gotel", "Gotel O. C. Z., Finkelstein A. C. W. An analysis of the requirements traceability problem. *Proceedings of the First International Conference on Requirements Engineering (ICRE ’94)*. Los Alamitos : IEEE Computer Society, 1994. P. 94–101. DOI: 10.1109/ICRE.1994.292398."),
    ("a12", "Hatahet A., Knieke C., Rausch A. Generating Software Architecture Description from Source Code using Reverse Engineering and Large Language Model. *ACM/IEEE International Conference on Model Driven Engineering Languages and Systems Companion (MODELS-C 2025)*. 2025. DOI: 10.1109/MODELS-C68889.2025.00080. arXiv:2511.05165."),
    ("c1", "LaVoie C., Lugo E. A., Topcu T. G., Kara L. B. Natural-Language to SysMLv2 Translation via Conformance-Driven Iterative Refinement. arXiv:2607.14162. 2026."),
    ("larman", "Larman C. Applying UML and Patterns: An Introduction to Object-Oriented Analysis and Design and Iterative Development. 3rd ed. Upper Saddle River, NJ : Prentice Hall PTR, 2004."),
    ("lehman", "Lehman M. M. Programs, life cycles, and laws of software evolution. *Proceedings of the IEEE*. 1980. Vol. 68, No. 9. P. 1060–1076. DOI: 10.1109/PROC.1980.11805."),
    ("d5", "Marchezan L., Kretschmer R., Assunção W. K. G., Reder A., Egyed A. Generating repairs for inconsistent models. *Software and Systems Modeling*. 2023. Vol. 22. DOI: 10.1007/s10270-022-00996-0."),
    ("b5", "Midolo A., Tramontana E., Di Penta M. From Human to Machine Refactoring: Assessing GPT-4’s Impact on Python Class Quality and Readability. arXiv:2601.13139. 2026."),
    ("uml", "OMG Unified Modeling Language (OMG UML) : specification. Version 2.5.1. Object Management Group, 2017. Document number formal/17-12-05. URL: https://www.omg.org/spec/UML/2.5.1/"),
    ("h6", "Peldszus S. Security Compliance in Model-Driven Software Development. Cham : Springer, 2024. DOI: 10.1007/978-3-031-44412-8_4."),
    ("b7", "Piao Y. C. K., Paul J. C., Silva L. D., Dakhel A. M. et al. Refactoring with LLMs: Bridging Human Expertise and Machine Understanding. arXiv:2510.03914. 2025."),
    ("spanoudakis", "Spanoudakis G., Zisman A. Inconsistency management in software engineering: Survey and open research issues. *Handbook of Software Engineering and Knowledge Engineering*. Vol. 1. Singapore : World Scientific, 2001. P. 329–380."),
    ("a22", "Tinnes C., Welter A., Apel S. Software Model Evolution with Large Language Models: Experiments on Simulated, Public, and Industrial Datasets. *Proceedings of the 47th International Conference on Software Engineering (ICSE 2025)*. 2025. DOI: 10.1109/ICSE55347.2025.00112."),
    ("a4", "Văduva A., Andreescu A., Oprea S., Bâra A. Code2UML: Agentic LLMs with context engineering for scalable software visualization. arXiv:2605.24453. 2026."),
    ("b2", "Wang Y., Li R., Liang P., Cai Y. et al. Using LLMs in Software Design: An Empirical Study of GitHub and A Practitioner Survey. arXiv:2605.01392. 2026."),
    ("b1", "Xiao B., Dong Y., Tang Y., Zhang M. et al. OODEval: Evaluating Large Language Models on Object-Oriented Design. arXiv:2601.07602. 2026."),
    ("b4", "Xu Y., Yang J., Chen T.-H. et al. SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring. arXiv:2602.03712. 2026."),
    ("b10", "Zhang Z., Wen E., Tempero E. Can LLMs Produce Better Object-Oriented Designs than Human-Involved Development? arXiv:2605.19901. 2026."),
]
NUM = {k: i for i, (k, _) in enumerate(REFS, 1)}
for p in sorted(T.glob("8_3_part*.md")):
    s = p.read_text(encoding="utf-8")
    s = re.sub(r"\[(@\w+(?:;\s*@\w+)*)\]",
               lambda m: "[" + "; ".join(str(NUM[k.strip()[1:]]) for k in m.group(1).split(";")) + "]", s)
    s = s.replace("@@REFS@@", "\n".join(f"{i}. {t}" for i, (_, t) in enumerate(REFS, 1)))
    p.write_text(s, encoding="utf-8")
    print(p.name, "залишилось:", re.findall(r"\[@\w+", s))
