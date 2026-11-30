"""Нумерація посилань [@ключ] у частинах 8.2 за алфавітним списком джерел (ДСТУ 8302:2015)."""
import re
from pathlib import Path

T = Path(__file__).resolve().parents[2] / "text"
REFS = [
    ("i7", "Alfraihi H., Lano K. Trends and Insights into the Use of Model-Driven Engineering: A Survey. *ACM/IEEE International Conference on Model Driven Engineering Languages and Systems Companion (MODELS-C 2023)*. 2023. DOI: 10.1109/MODELS-C59198.2023.00058."),
    ("i2", "Alfraihi H., Lano K. Report from MDE practice: An interview-based evaluation of model-driven engineering uses. *PLoS ONE*. 2025. DOI: 10.1371/journal.pone.0335461."),
    ("barr", "Barr E. T., Harman M., McMinn P., Shahbaz M., Yoo S. The Oracle Problem in Software Testing: A Survey. *IEEE Transactions on Software Engineering*. 2015. Vol. 41, No. 5. P. 507–525. DOI: 10.1109/TSE.2014.2372785."),
    ("b9", "Cordeiro J., Noei S., Zou Y. An Empirical Study on the Code Refactoring Capability of Large Language Models. arXiv:2411.02320. 2024."),
    ("demillo", "DeMillo R. A., Lipton R. J., Sayward F. G. Hints on Test Data Selection: Help for the Practicing Programmer. *Computer*. 1978. Vol. 11, No. 4. P. 34–41. DOI: 10.1109/C-M.1978.218136."),
    ("d10", "Di Ruscio D., Kolovos D., de Lara J., Pierantonio A., Tisi M., Wimmer M. Low-code development and model-driven engineering: Two sides of the same coin? *Software and Systems Modeling*. 2022. DOI: 10.1007/s10270-021-00970-2."),
    ("endres", "Endres M., Fakhoury S., Chakraborty S., Lahiri S. K. Can Large Language Models Transform Natural Language Intent into Formal Method Postconditions? *Proceedings of the ACM on Software Engineering*. 2024. Vol. 1, FSE. arXiv:2310.01831."),
    ("ernst", "Ernst M. D., Perkins J. H., Guo P. J., McCamant S., Pacheco C., Tschantz M. S., Xiao C. The Daikon system for dynamic detection of likely invariants. *Science of Computer Programming*. 2007. Vol. 69, No. 1–3. P. 35–45. DOI: 10.1016/j.scico.2007.01.015."),
    ("gogolla", "Gogolla M., Büttner F., Richters M. USE: A UML-based specification environment for validating UML and OCL. *Science of Computer Programming*. 2007. Vol. 69, No. 1–3. P. 27–34. DOI: 10.1016/j.scico.2007.01.013."),
    ("hoare", "Hoare C. A. R. An Axiomatic Basis for Computer Programming. *Communications of the ACM*. 1969. Vol. 12, No. 10. P. 576–580. DOI: 10.1145/363235.363259."),
    ("jia", "Jia Y., Harman M. An Analysis and Survey of the Development of Mutation Testing. *IEEE Transactions on Software Engineering*. 2011. Vol. 37, No. 5. P. 649–678. DOI: 10.1109/TSE.2010.62."),
    ("h9", "Jurgelaitis M., Čeponienė L., Butkienė R. Solidity Code Generation From UML State Machines in Model-Driven Smart Contract Development. *IEEE Access*. 2022. Vol. 10. DOI: 10.1109/ACCESS.2022.3162227."),
    ("g4", "Kourouklidis P., Kolovos D., Noppen J., Matragkas N. A Domain-Specific Language for Monitoring ML Model Performance. *ACM/IEEE International Conference on Model Driven Engineering Languages and Systems Companion (MODELS-C 2023)*. 2023. DOI: 10.1109/MODELS-C59198.2023.00056."),
    ("leavens", "Leavens G. T., Baker A. L., Ruby C. Preliminary Design of JML: A Behavioral Interface Specification Language for Java. *ACM SIGSOFT Software Engineering Notes*. 2006. Vol. 31, No. 3. P. 1–38. DOI: 10.1145/1127878.1127884."),
    ("leucker", "Leucker M., Schallhart C. A brief account of runtime verification. *The Journal of Logic and Algebraic Programming*. 2009. Vol. 78, No. 5. P. 293–303. DOI: 10.1016/j.jlap.2008.08.004."),
    ("madeyski", "Madeyski L., Orzeszyna W., Torkar R., Józala M. Overcoming the Equivalent Mutant Problem: A Systematic Literature Review and a Comparative Experiment of Second Order Mutation. *IEEE Transactions on Software Engineering*. 2014. Vol. 40, No. 1. P. 23–42. DOI: 10.1109/TSE.2013.44."),
    ("meyer92", "Meyer B. Applying “Design by Contract”. *Computer*. 1992. Vol. 25, No. 10. P. 40–51. DOI: 10.1109/2.161279."),
    ("meyer97", "Meyer B. Object-Oriented Software Construction. 2nd ed. Upper Saddle River, NJ : Prentice Hall, 1997. 1254 p."),
    ("b5", "Midolo A., Tramontana E., Di Penta M. From Human to Machine Refactoring: Assessing GPT-4’s Impact on Python Class Quality and Readability. arXiv:2601.13139. 2026."),
    ("h6", "Peldszus S. Security Compliance in Model-Driven Software Development. Cham : Springer, 2024. DOI: 10.1007/978-3-031-44412-8_4."),
    ("h4", "Peldszus S., Bürger J., Jürjens J. UMLsecRT: Reactive Security Monitoring of Java Applications With Round-Trip Engineering (Summary). *Fraunhofer-Publica*. 2024. DOI: 10.24406/publica-10237."),
    ("j2", "Saleem S., Malik S. U. R., Mehboob B., Alroobaea R., Algarni S. A UML-based Approach towards Test Case Generation and Optimization. *KSII Transactions on Internet and Information Systems*. 2024. Vol. 18, No. 3. DOI: 10.3837/tiis.2024.03.006."),
    ("b4", "Xu Y., Yang J., Chen T.-H. et al. SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring. arXiv:2602.03712. 2026."),
    ("j1", "Yang Z., Huang R., Cui C., Niu N., Towey D. Requirements-Based Test Generation: A Comprehensive Survey. arXiv:2505.02015. 2025."),
]
NUM = {k: i for i, (k, _) in enumerate(REFS, 1)}
for p in sorted(T.glob("8_2_part*.md")):
    s = p.read_text(encoding="utf-8")
    s = re.sub(r"\[(@\w+(?:;\s*@\w+)*)\]",
               lambda m: "[" + "; ".join(str(NUM[k.strip()[1:]]) for k in m.group(1).split(";")) + "]", s)
    s = s.replace("@@REFS@@", "\n".join(f"{i}. {t}" for i, (_, t) in enumerate(REFS, 1)))
    p.write_text(s, encoding="utf-8")
    print(p.name, "залишилось:", re.findall(r"\[@\w+", s))
