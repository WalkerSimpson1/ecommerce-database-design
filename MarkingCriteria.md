# ST207 Databases — Assignment 1 (AT2026)

---

## Question 1 — Conceptual/E-R modelling

**Assessed:** Suitability and completeness of the proposed e-commerce scenario; entities, attributes, relationships and cardinalities; design rationale; support for the proposed use cases.

### Fail (below 50)
The model is incomplete, inconsistent or unsuitable for the proposed e-commerce scenario. Important entities, attributes, relationships or cardinalities are missing or incorrect. The model does not support the stated use cases, and design decisions are poorly explained or absent.

### Pass (50–59)
The model captures a plausible basic e-commerce scenario, with most essential entities, attributes, relationships and cardinalities represented. Some omissions, inconsistencies or weakly justified decisions remain, but the main business processes are understandable.

### Merit (60–69)
The model is coherent and complete for the chosen minimum e-commerce scenario, and technically correct. Relationships and cardinalities are appropriate, and the design supports the proposed use cases. There are sensible, well-explained choices about scope, optional and mandatory participation, attributes and constraints.

### Distinction (70+)
The model demonstrates exceptional design judgement. It captures the essential business processes without unnecessary complexity, while making insightful and well-justified design choices or extensions. Relationships, cardinalities and assumptions are consistently correct, and the model clearly supports realistic and meaningful use cases.

---

## Question 2 — Relational modelling

**Assessed:** Correct mapping from the conceptual model; primary and foreign keys; attribute definitions; normalisation; relationship implementation; explicit integrity rules.

### Fail (below 50)
The relational schema is incomplete or substantially inconsistent with the conceptual model. Keys, data types, foreign keys or relationship mappings are missing or incorrect, compromising the intended functionality.

### Pass (50–59)
The main entities and relationships are mapped into tables, with most keys and attributes correctly specified. Some mapping errors, redundant information or insufficiently justified choices remain.

### Merit (60–69)
The relational schema accurately implements the conceptual model, with correct primary and foreign keys, appropriate data types, nullability and relationship mappings. Redundancy is avoided, and important design decisions and integrity requirements are explained.

### Distinction (70+)
The schema is exceptionally well designed, with rigorous and consistent mapping, sound normalisation, and thoughtful treatment of optionality, relationship attributes and integrity requirements. Any denormalisation, views or other extensions are justified by the intended use rather than added unnecessarily.

---

## Question 3 — Database creation and DDL

**Assessed:** Whether the database can be created successfully and faithfully implements the relational schema, including keys, constraints and relationships.

### Fail (below 50)
The DDL is missing, does not execute correctly, or creates a database with significant structural or integrity errors.

### Pass (50–59)
The database can be created with minor issues that do not fundamentally prevent its use. Most tables, keys, relationships and basic constraints are implemented.

### Merit (60–69)
The DDL executes correctly and faithfully implements the relational model. Primary keys, foreign keys, nullability, uniqueness, domain restrictions and other relevant constraints are appropriately defined. The code is clear and documented.

### Distinction (70+)
The implementation is exceptionally robust and consistent w.r.t. to the relational model. Constraints are selected and implemented thoughtfully, dependencies are handled correctly, and the DDL demonstrates a clear understanding of how design decisions translate into an operational database.

---

## Question 4 — Data loading 

**Assessed:** Data validity, diversity, representativeness, compatibility with the model and ability to demonstrate the proposed use cases.

### Fail (below 50)
The database contains insufficient or inconsistent data to demonstrate the intended functionality. Important relationships are unpopulated, or the submitted data and generation process are missing or inadequately explained.

### Pass (50–59)
There is enough compatible data to execute the principal queries and demonstrate basic functionality. Some cases, categories or edge conditions are poorly represented.

### Merit (60–69)
The data is sufficiently varied and consistent to demonstrate all proposed use cases. The dataset reflects the chosen scenario, includes relevant variation across entities and relationships, and is adequately documented, with data sources or generation procedures explained.

### Distinction (70+)
The data is thoughtfully designed or selected to approximate realistic business conditions and support meaningful analysis. It covers relevant edge cases, varied customer or product behaviour, and less common but important scenarios. Data generation, processing and consistency checks are clearly documented.

---

## Question 5 — SQL programming and use cases

**Assessed:** Quality and relevance of up to three use cases; correctness of their queries; mastery of complex SQL and analytical reasoning; usefulness of results.

### Fail (below 50)
Use cases are missing, poorly specified or unsupported by working queries. Queries contain substantial errors, retrieve incorrect or incomplete results, or fail to address the intended business questions. Required results are missing.

### Pass (50–59)
The use cases are plausible and the queries generally work, demonstrating basic SQL competence. Queries rely mainly on standard joins, filtering and aggregation, with limited analytical depth or some weaknesses in the relevance and interpretation of results.

### Merit (60–69)
The use cases are well chosen and clearly justified, and their queries execute correctly and return relevant results. Clear demonstration of good command of complex SQL, using appropriate combinations of joins, subqueries, aggregation, CTEs and window functions. At least some queries provide meaningful analytical insights beyond basic data retrieval. Code and results are clearly documented.

### Distinction (70+)
The use cases and queries demonstrate exceptional SQL mastery and analytical insight. Queries combine advanced constructs appropriately, handle edge cases, avoid unnecessary complexity and produce meaningful results for realistic business questions. Analytical queries demonstrate sophisticated reasoning, such as ranking, segmentation, trends, comparisons, basket analysis or customer behaviour, where relevant to the chosen scenario. The implementation is correct, efficient and clearly justified.

---

## Question 6 — Database consistency, integrity and triggers

**Assessed:** Understanding of database integrity; selection of appropriate trigger scenarios; correctness of trigger implementations; evidence that valid and invalid operations are handled as intended.

### Fail (below 50)
Triggers are missing, incorrect or ineffective. The selected scenarios do not address meaningful integrity risks. Demonstration of both a successful operation and a violation that activates the trigger is missing.

### Pass (50–59)
Two relevant trigger scenarios are attempted, with broadly correct implementations. The demonstrations show normal and invalid operations, but some logic, error handling or explanation may be weak. There is demonstration of basic understanding of database consistency.

### Merit (60–69)
Both triggers are correctly implemented and address meaningful integrity risks in the chosen scenario. Successful operations and appropriate rejection of invalid operations are demonstrated. The triggers are consistent with the schema and other constraints, and their purpose and behaviour are clearly explained.

### Distinction (70+)
Both triggers address carefully selected, potentially challenging integrity scenarios and are implemented robustly. A strong understanding of database state, dependencies and the consequences of invalid operations are demonstrated. Tests convincingly demonstrate correct behaviour, including relevant edge cases, and the solution avoids unintended side effects or inconsistencies.

---

## Presentation, documentation and reproducibility

### Fail (below 50)
Poor presentation. Messy and/or missing sections in the report. Messy and/or non-documented code. Figures not clear or missing explanations. Report does not respect page limit. Any missing deliverables.

### Pass (50–59)
Good report with the necessary sections and within page limit, with points to be better detailed. Clear figures/outputs and explanations, with points for improvement. Good quality and structure of all delivered products.

### Merit (60–69)
Well-structured report with the necessary sections, within the page limit and minor points for improvement. Clear figures/outputs and explanations, with minor improvement. Good quality and structure of all delivered products, allowing reproducibility.

### Distinction (70+)
Well-structured report with the necessary sections, within the page limit and no points for improvement. 
Clear figures/outputs and sound explanations, with no need for improvement. Justification of extensions/modifications approximating real scenarios and discussion of any trade-offs or business insights provided by the target queries. Good quality and structure of all delivered products, allowing reproducibility.

---