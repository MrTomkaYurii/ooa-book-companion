"""Нумерація посилань [@ключ] у частинах 9.3 (ДСТУ 8302:2015).

Метадані корпусу звірено з articles/metadata.json (2026-11-29).
Записи поза корпусом (omg_*, iso*) — номери документів ПЕРЕВІРИТИ на omg.org / iso.org перед здачею.
Ключі, не використані в тексті, перед збиранням видалити (скрипт попереджає).

  python book/ch09/code/p93/refs.py          # замінити ключі номерами, вставити список
  python book/ch09/code/p93/refs.py --check  # лише звіт: невідомі й невикористані ключі
"""
import re
import sys
from pathlib import Path

T = Path(__file__).resolve().parents[2] / "text"
REFS = [
    ("c10", "Akundi A., Mondragon O., Ankobiah W., Luna S. Perceptions and the extent of Model-Based Systems Engineering (MBSE) use – An industry survey. *2022 IEEE International Systems Conference (SysCon)*. 2022."),
    ("c2", "Al-Shami H., Malik R., Ala-Laurinaho R., Vepsäläinen J., Viitala R. Automated Semantic Fault Localization in SysML v2: A Human-in-the-Loop Framework Using Knowledge-Graph Augmented LLMs. arXiv:2606.23395. 2026."),
    ("d7", "Aslam K., Chen Y., Butt M. M., Malavolta I. Cross-Platform Real-Time Collaborative Modeling: An Architecture and a Prototype Implementation via EMF.Cloud. *IEEE Access*. 2023. DOI: 10.1109/ACCESS.2023.3276872."),
    ("c11", "Bajaj M., Friedenthal S. A., Seidewitz E. Systems Modeling Language (SysML v2) Support for Digital Engineering. *INCOSE INSIGHT*. 2022. DOI: 10.1002/inst.12367."),
    ("d9", "Barriga A., Heldal R., Rutle A., Iovino L. PARMOREL: a framework for customizable model repair. *Software and Systems Modeling*. 2022. Vol. 21. P. 1739–1762. DOI: 10.1007/s10270-022-01005-0."),
    ("c6", "Bouamra Y., Yun B., Poisson A., Armetta F. SysTemp: A Multi-Agent System for Template-Based Generation of SysML v2. arXiv:2506.21608. 2025."),
    ("d2", "Cabot J. Low-Modeling of Software Systems. arXiv:2402.18375. 2024."),
    ("a34", "Chechik M., Combemale B., Gray J., Rumpe B. Agentic AI in the next frontier of model-based software engineering: the arrival of AI-hyper-agile software engineering methods? *Software and Systems Modeling*. 2026. DOI: 10.1007/s10270-026-01362-0."),
    ("d1", "Dalle Lucca Tosi M., Cánovas Izquierdo J. L., Cabot J. A Metascience Study of the Low-Code Scientific Field. *Journal of Object Technology*. 2025. Vol. 24, No. 2. DOI: 10.5381/jot.2025.24.2.a10."),
    ("d8", "David I., Syriani E. Real-time Collaborative Multi-Level Modeling by Conflict-Free Replicated Data Types. *Software and Systems Modeling*. 2022. DOI: 10.1007/s10270-022-01054-5."),
    ("a20", "Di Rocco J., Di Ruscio D., Di Sipio C., Nguyen P. T., Rubei R. On the use of Large Language Models in Model-Driven Engineering. arXiv:2410.17370. 2024."),
    ("d10", "Di Ruscio D., Kolovos D., de Lara J., Pierantonio A., Tisi M., Wimmer M. Low-code development and model-driven engineering: Two sides of the same coin? *Software and Systems Modeling*. 2022. DOI: 10.1007/s10270-021-00970-2."),
    ("d6", "Di Sipio C., Di Rocco J., Di Ruscio D., Nguyen P. T. MORGAN: a modeling recommender system based on graph kernel. *Software and Systems Modeling*. 2023. DOI: 10.1007/s10270-023-01102-8."),
    ("e4", "Ejersbo H., Lausdahl K., Frasheri M., Esterle L. fmiSwap: Run-time Swapping of Models for Co-simulation and Digital Twins. arXiv:2304.07328. 2023."),
    ("c8", "Elaasar M., Hamou-Lhadj A., Oakes B., Hamdaqa M. Model-Based Systems Engineering Perspectives: A Survey of Practitioner Experiences and Challenges. *System Analysis and Modelling (SAM 2025)* : preprint. 2025."),
    ("d3", "Elekes M., Molnár V., Micskei Z. To Do or Not to Do: Semantics and Patterns for Do Activities in UML PSSM State Machines. *IEEE Transactions on Software Engineering*. 2024. DOI: 10.1109/TSE.2024.3422845."),
    ("d4", "Elekes M., Molnár V., Micskei Z. Assessing the specification of modelling language semantics: a study on UML PSSM. *Software Quality Journal*. 2023. DOI: 10.1007/s11219-023-09617-5."),
    ("c9", "Henderson K., Salado A. The Effects of Organizational Structure on MBSE Adoption in Industry: Insights from Practitioners. *Engineering Management Journal*. 2023. DOI: 10.1080/10429247.2023.2210494."),
    ("iso23247", "ISO 23247-1:2021. Automation systems and integration — Digital twin framework for manufacturing — Part 1: Overview and general principles. Geneva : ISO, 2021."),
    ("iso30173", "ISO/IEC 30173:2023. Digital twin — Concepts and terminology. Geneva : ISO/IEC, 2023."),
    ("c7", "Karagoz E. A Co-Simulation-Enabled Digital Engineering Environment for Automated Requirements Verification in Sustainable Systems : preprint. *Preprints*. 2025. DOI: 10.20944/preprints202508.0049.v1."),
    ("c1", "LaVoie C., Lugo E. A., Topcu T. G., Kara L. B. Natural-Language to SysMLv2 Translation via Conformance-Driven Iterative Refinement. arXiv:2607.14162. 2026."),
    ("e1", "Lehner D., Zhang J., Pfeiffer J., Sint S., Splettstößer A.-K., Wimmer M., Wortmann A. Model-driven engineering for digital twins: a systematic mapping study. *Software and Systems Modeling*. 2025. DOI: 10.1007/s10270-025-01264-7."),
    ("c5", "Li Z., Husung S., Wang H. LLM-Assisted Semantic Alignment and Integration in Collaborative Model-Based Systems Engineering Using SysML v2. *2025 IEEE International Symposium on Systems Engineering (ISSE)*. 2025. DOI: 10.1109/ISSE65546.2025.11369983."),
    ("c3", "Liu Y., Hou J., Zhang H., Lu Z. MAS4SysML: A Multi-Agent Framework for SysML v2 Model Generation from Natural Language. *Journal of Visualized Experiments (JoVE)*. 2026. DOI: 10.3791/70395."),
    ("d11", "López J. A. H., Izquierdo J. L. C., Cuadrado J. S. ModelSet: a dataset for machine learning in model-driven engineering. *Software and Systems Modeling*. 2022. DOI: 10.1007/s10270-021-00929-3."),
    ("d5", "Marchezan L., Kretschmer R., Assunção W. K. G., Reder A., Egyed A. Generating repairs for inconsistent models. *Software and Systems Modeling*. 2023. Vol. 22. DOI: 10.1007/s10270-022-00996-0."),
    ("e2", "Michael J., Cleophas L., Zschaler S., Clark T., Combemale B. et al. Model-Driven Engineering for Digital Twins: Opportunities and Challenges. *Systems Engineering*. 2025. DOI: 10.1002/sys.21815."),
    ("e3", "Muctadir H. M., Manrique Negrin D. A., Gunasekaran R., Cleophas L., van den Brand M., Haverkort B. R. H. M. Current trends in digital twin development, maintenance, and operation: an interview study. *Software and Systems Modeling*. 2024. DOI: 10.1007/s10270-024-01167-z."),
    ("omg_kerml", "OMG Kernel Modeling Language (KerML) : specification. Version 1.0. Object Management Group, 2025. URL: https://www.omg.org/spec/KerML/1.0/"),
    ("omg_ocl", "OMG Object Constraint Language (OCL) : specification. Version 2.4. Object Management Group, 2014. Document number formal/14-02-03. URL: https://www.omg.org/spec/OCL/2.4/"),
    ("omg_sysml2", "OMG Systems Modeling Language (SysML) : specification. Version 2.0. Object Management Group, 2025. URL: https://www.omg.org/spec/SysML/2.0/"),
    ("uml", "OMG Unified Modeling Language (OMG UML) : specification. Version 2.5.1. Object Management Group, 2017. Document number formal/17-12-05. URL: https://www.omg.org/spec/UML/2.5.1/"),
    ("c4", "Stein A., Kizgin U. V., Waldmann N., Käberich B. et al. Prompt-Strategy-Driven SysML-v2 Artefact Generation Using Large Language Models for Model-Based Systems Engineering. *AI*. 2026. Vol. 7. DOI: 10.3390/ai7080274."),
    ("e5", "Thelen A., Zhang X., Fink O., Lu Y. et al. A Comprehensive Review of Digital Twin — Part 1: Modeling and Twinning Enabling Technologies. arXiv:2208.14197. 2022."),
]
NUM = {k: i for i, (k, _) in enumerate(REFS, 1)}
KEY = re.compile(r"\[(@\w+(?:;\s*@\w+)*)\]")


def main(check=False):
    used = set()
    for p in sorted(T.glob("9_3_part*.md")):
        s = p.read_text(encoding="utf-8")
        keys = [k.strip()[1:] for m in KEY.finditer(s) for k in m.group(1).split(";")]
        used.update(keys)
        unknown = sorted(set(keys) - NUM.keys())
        if unknown:
            print(p.name, "НЕВІДОМІ ключі:", unknown)
        if check or unknown:
            continue
        s = KEY.sub(lambda m: "[" + "; ".join(str(NUM[k.strip()[1:]]) for k in m.group(1).split(";")) + "]", s)
        s = s.replace("@@REFS@@", "\n".join(f"{i}. {t}" for i, (_, t) in enumerate(REFS, 1)))
        p.write_text(s, encoding="utf-8")
        print(p.name, "залишилось:", re.findall(r"\[@\w+", s))
    unused = [k for k, _ in REFS if k not in used]
    if unused:
        print("Невикористані ключі (видалити з REFS перед збиранням):", unused)


if __name__ == "__main__":
    main(check="--check" in sys.argv)
