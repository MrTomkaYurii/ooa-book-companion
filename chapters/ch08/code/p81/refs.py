"""Нумерація посилань [@ключ] у частинах 8.1 за алфавітним списком джерел (ДСТУ 8302:2015)."""
import re
from pathlib import Path

T = Path(__file__).resolve().parents[2] / "text"
REFS = [
    ("beck", "Beck K., Cunningham W. A Laboratory for Teaching Object-Oriented Thinking. *ACM SIGPLAN Notices (OOPSLA ’89)*. 1989. Vol. 24, No. 10. P. 1–6. DOI: 10.1145/74878.74879."),
    ("ck", "Chidamber S. R., Kemerer C. F. A Metrics Suite for Object Oriented Design. *IEEE Transactions on Software Engineering*. 1994. Vol. 20, No. 6. P. 476–493. DOI: 10.1109/32.295895."),
    ("b3", "Chowdhury O., Savarimuthu B. T. R., Licorish S. A. A Pilot Study on Detecting Software Design Patterns with Large Language Models: An Empirical Evaluation. arXiv:2604.17329. 2026."),
    ("b11", "Cipriano B. P., Alves P. LLMs Still Can’t Avoid Instanceof: An Investigation Into GPT-3.5, GPT-4 and Bard’s Capacity to Handle Object-Oriented Programming Assignments. *Proceedings of the 46th International Conference on Software Engineering: Software Engineering Education and Training (ICSE-SEET ’24)*. 2024. arXiv:2403.06254."),
    ("evans", "Evans E. Domain-Driven Design: Tackling Complexity in the Heart of Software. Boston : Addison-Wesley, 2003. 529 p."),
    ("fowler", "Fowler M. Patterns of Enterprise Application Architecture. Boston : Addison-Wesley, 2002. 533 p."),
    ("gamma", "Gamma E., Helm R., Johnson R., Vlissides J. Design Patterns: Elements of Reusable Object-Oriented Software. Reading, MA : Addison-Wesley, 1994. 395 p."),
    ("jacobson", "Jacobson I., Christerson M., Jonsson P., Övergaard G. Object-Oriented Software Engineering: A Use Case Driven Approach. Wokingham : Addison-Wesley, 1992. 524 p."),
    ("larman", "Larman C. Applying UML and Patterns: An Introduction to Object-Oriented Analysis and Design and Iterative Development. 3rd ed. Upper Saddle River, NJ : Prentice Hall PTR, 2004."),
    ("f2", "Levezinho M., Kapferer S., Zimmermann O., Silva A. R. Domain-Driven Design Representation of Monolith Candidate Decompositions Based on Entity Accesses. arXiv:2407.02512. 2024."),
    ("a2", "Liang J., Liang P., Wang C. UML Class Diagram Evaluation and Repair Strategies based on LLMs. arXiv:2608.28800. 2026."),
    ("lieberherr", "Lieberherr K. J., Holland I. M. Assuring Good Style for Object-Oriented Programs. *IEEE Software*. 1989. Vol. 6, No. 5. P. 38–48. DOI: 10.1109/52.35588."),
    ("d5", "Marchezan L., Kretschmer R., Assunção W. K. G., Reder A., Egyed A. Generating repairs for inconsistent models. *Software and Systems Modeling*. 2023. Vol. 22. DOI: 10.1007/s10270-022-00996-0."),
    ("martin", "Martin R. C. Agile Software Development: Principles, Patterns, and Practices. Upper Saddle River, NJ : Prentice Hall, 2003. 529 p."),
    ("meyer", "Meyer B. Object-Oriented Software Construction. 2nd ed. Upper Saddle River, NJ : Prentice Hall, 1997. 1254 p."),
    ("b5", "Midolo A., Tramontana E., Di Penta M. From Human to Machine Refactoring: Assessing GPT-4’s Impact on Python Class Quality and Readability. arXiv:2601.13139. 2026."),
    ("uml", "OMG Unified Modeling Language (OMG UML) : specification. Version 2.5.1. Object Management Group, 2017. Document number formal/17-12-05. URL: https://www.omg.org/spec/UML/2.5.1/"),
    ("f4", "Özkan O., Babur Ö., van den Brand M. Domain-Driven Design in Software Development: A Systematic Literature Review on Implementation, Challenges, and Effectiveness. *Journal of Systems and Software*. 2025. DOI: 10.1016/j.jss.2025.112537. arXiv:2310.01905."),
    ("b8", "Pan Z., Song X., Wang Y., Cao R. et al. Do Code LLMs Understand Design Patterns? arXiv:2501.04835. 2025."),
    ("parnas", "Parnas D. L. On the Criteria To Be Used in Decomposing Systems into Modules. *Communications of the ACM*. 1972. Vol. 15, No. 12. P. 1053–1058. DOI: 10.1145/361598.361623."),
    ("b6", "Pehlivan F., Ergüzen A. Ü., Yengejeh S. M., Lami M. et al. Are We SOLID Yet? An Empirical Study on Prompting LLMs to Detect Design Principle Violations. arXiv:2509.03093. 2025."),
    ("stevens", "Stevens W. P., Myers G. J., Constantine L. L. Structured design. *IBM Systems Journal*. 1974. Vol. 13, No. 2. P. 115–139. DOI: 10.1147/sj.132.0115."),
    ("b2", "Wang Y., Li R., Liang P., Cai Y. et al. Using LLMs in Software Design: An Empirical Study of GitHub and A Practitioner Survey. arXiv:2605.01392. 2026."),
    ("wbmckean", "Wirfs-Brock R., McKean A. Object Design: Roles, Responsibilities, and Collaborations. Boston : Addison-Wesley, 2003. 390 p."),
    ("wbwilk", "Wirfs-Brock R., Wilkerson B. Object-Oriented Design: A Responsibility-Driven Approach. *ACM SIGPLAN Notices (OOPSLA ’89)*. 1989. Vol. 24, No. 10. P. 71–75. DOI: 10.1145/74878.74885."),
    ("b1", "Xiao B., Dong Y., Tang Y., Zhang M. et al. OODEval: Evaluating Large Language Models on Object-Oriented Design. arXiv:2601.07602. 2026."),
    ("b10", "Zhang Z., Wen E., Tempero E. Can LLMs Produce Better Object-Oriented Designs than Human-Involved Development? arXiv:2605.19901. 2026."),
]
NUM = {k: i for i, (k, _) in enumerate(REFS, 1)}
for p in sorted(T.glob("8_1_part*.md")):
    s = p.read_text(encoding="utf-8")
    s = re.sub(r"\[(@\w+(?:;\s*@\w+)*)\]",
               lambda m: "[" + "; ".join(str(NUM[k.strip()[1:]]) for k in m.group(1).split(";")) + "]", s)
    s = s.replace("@@REFS@@", "\n".join(f"{i}. {t}" for i, (_, t) in enumerate(REFS, 1)))
    p.write_text(s, encoding="utf-8")
    left = re.findall(r"@\w+", s)
    print(p.name, "залишилось ключів:", left)
