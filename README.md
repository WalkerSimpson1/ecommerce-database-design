# Assignment 1 (AT2026)

## Target database: E-COMMERCE DATABASE

You have been asked to design and implement a database for an e-Commerce platform. Your client has allowed you to choose which entities and relationships must be represented in the system, considering the minimum functioning of the system, but also entities and relationships needed to map specific cases. You should rely on your knowledge of database models and experience with e-Commerce platforms to help you shape the best database application for your client!

### Questions

**Question 1 – Conceptual/E-R modelling:** design a conceptual/Entity-Relationship (E-R) model that addresses the database context. Your model must include all necessary entities and attributes, as well as all relationships and cardinalities, based on what you consider to be a minimal database for an e-commerce system. You may refer to existing e-commerce platforms—such as Amazon, eBay, fashion retailers, supermarkets, music stores, etc.—and consider the frequent use cases (queries and operations) that the database must support to justify your design decisions. Be sure to indicate all cardinalities using Crow's foot notation. Before moving on to Question 2, verify that your conceptual model is fully consistent with the database context.

**Question 2 – Relational modelling:** design a relational model/schema based on your conceptual model (E-R model). Ensure that your relational model includes the entities and attributes present in the conceptual model, as well as all the relationships. Make sure that all cardinalities are correctly translated from the conceptual model (tip: review course materials and other sources on how one-to-one, one-to-many, and many-to-many relationships are mapped to relational schemas). Verify that all foreign keys are defined and that all attributes have appropriate data types and constraints (such as whether or not null values ​​are permitted). Carefully check your relational model before creating the database.

**Question 3 – Database creation:** create the database based on your relational model. Write (or generate from your relational model) DDL statements (i.e. `CREATE TABLE…`) to create all tables and relationships. You can decide whether a table will be a base table or a view, based on the data you are storing in each case and the intend usage of each table. For instance, how to capture multiple orders from a single customer or how to put the list of products into a single order. For any views, you may consider creating and populating the base tables first and then creating the necessary views. In some cases, you need to relax some constraints (for instance, foreign keys) to be able to create all tables and later alter the table structure to include the foreign keys. Check carefully whether this is the case in your database model.

**Question 4 – Data loading:** you should populate your database with enough data to allow for the execution of the proposed queries. You may use existing datasets (for example, from Kaggle, UCI, or other sources), generate synthetic data, or combine both approaches. Ensure a good distribution of data across categories; for instance, include an appropriate number of products in each category, customers distributed across different groups or profiles (if applicable), and records of accepted or declined payments (if the scenario involves such transactions). Consider, once again, the frequent use cases (queries and operations) that the database must support, and ensure that the data allows for their simulation. You can use DML commands (such as `INSERT INTO...`) to add data to the database, or load information from existing or synthetic datasets. Make sure that the data is fully compatible with your database model (schema).

**Question 5 – SQL programming:** define three use cases to your database, being each use case comprised by up to three queries. For instance, the database may allow the user to heck for customer order history or perform basket analysis for marketing purposes. Think of which queries are necessary to implement each case. Think creatively and explore the whole set of SQL constructs: join, subqueries, aggregation functions, user-defined functions (UDF), window functions, common table expressions (CTEs) etc. Use cases can cover from basic operations (for instance, browsing products, basket management, customer register/profile maintenance, order management) to more complex ones, such as analytical queries.

**Question 6 – database consistency:** write triggers to keep your database consistent. You must check situations where a trigger is necessary, such as stock availability checks (for products or product variants, if any) and updates every time a consumer places an order. Think about frequent situations where the data might become inconsistent due to the database operation and write triggers to prevent that. **Pick two situations and write the necessary triggers**. You must demonstrate their use by showing (i) a query that passes the trigger (i.e. normal situation, no errors) and (ii) a query that violates any condition and *fires* the trigger, raising an error message. You can take screenshots of both cases and submit as part of your solution.

**Presentation:** ensure completeness and good quality of all outputs: legible, good resolution figures; diagrams created with professional tools (ERDPlus, draw.io, DBeaver etc); any data dictionary (for instance, a table describing each entity, attribute names, data types, constraints, description, sample values); and well-documented code (comments, query purpose and/or intended use). You must produce a complete and organised report, addressing all requested sections/information, along with a complete set of references and compliance with all necessary policies, including acknowledgement of generative AI usage and submission of chat logs. Check the *Deliverables* section for format and number of pages.

<hr>

## Assessment criteria

See [MarkingCriteria.md](./MarkingCriteria.md).

<hr>

## Key dates
* Assignment release: 23/10/2026, 5 pm
* Solution deadline: 06/11/2026, 3 pm (both GitHub and Moodle)
* Feedback and provisional marks: 27/11/2026, 8 pm
* Requests for extension: see corresponding section below.
* **Any requests for extensions will cause all provisional marks and feedback to be held until all submissions are completed!**

<hr>

## Database tools

You can use any database modelling tools and/or software in this assignment. You can also write all your solutions in a Python notebook with the necessary database libraries. There is no preference for any tools and no marks will be associated with your chosen tool. **Just make sure any submitted file (code file or report) clearly shows all requested outputs**.

<hr>

## Generative AI tools

As per School and course-specific policy, you may acknowledge the use of any generative AI tool in any part of your summative work. You may note that marks can be deducted if no acknowledgement is made and/or a substantial part of your work (especially coding) is done by these tools. See [Moodle](https://moodle.lse.ac.uk/course/view.php?id=16988) for guidance.

You may use these tools literally as an "assistant" and “co-pilot” to help you prototype your database models, generate synthetic data, and/or structure your SQL queries, but the final results must be your own, validated work.

<hr>

## References

Kaggle or any other data sources
* https://www.kaggle.com/datasets/zusmani/pakistans-largest-ecommerce-dataset/data
* https://www.kaggle.com/datasets/thedevastator/unlock-profits-with-e-commerce-sales-data/data?select=Sale+Report.csv
* https://www.kaggle.com/datasets/carrie1/ecommerce-data/data?select=data.csv

Synthetic data generation
* https://www.datacamp.com/tutorial/creating-synthetic-data-with-python-faker-tutorial
* https://www.turing.com/kb/synthetic-data-generation-techniques#generating-synthetic-data-using-python-based-libraries
* https://github.com/statice/awesome-synthetic-data
* https://docs.sdv.dev/sdv  and  https://github.com/sdv-dev/SDV
* https://www.forbes.com/sites/bernardmarr/2024/08/29/20-generative-ai-tools-for-creating-synthetic-data/
* https://www.tonic.ai/lp/end-critical-bugs

You can prompt any generative AI tools for synthetic data creation. See the attached file for an example prompt and useful tips.

<hr>

## Deliverables

**Remember to NOT include any identifiable information on your submission. Use your candidate number whenever necessary.**

* **Source file and exported image** of your **conceptual/E-R model**.
* **Source file and exported image** of your **relational model**. Make sure both images are legible (good size/resolution and clear font types).
* **Database (data/dump) file** (usually, a `.sql` or `.db` file).
* **Chat log** or **source file** used to generate synthetic data (if any).
* **Source file of your SQL statements**. This can be a Python program (if you have used it) or a text file (`.sql`) with all your DDL and DML commands. Make sure to document your code as necessary. If you used Python, export your notebook as a PDF file showing all outputs. If you use DB Browser, copy/paste all queries into a `.sql` file (safest option), as saving your DB Browser **doesn't** guarantee all queries are saved (usually only the active query in the `Execute SQL` tab).
* **PDF report** (up to 8 pages, excluding references) with the following structure:
  * your candidate number at the top of the document.
  * up to 1.5 A4 pages in your report explaining your conceptual/E-R model. You may include information on any partial/total specialisation, any assumptions related to optional (zero) and mandatory (one) cardinalities, use of NULL values, and any other aspects of your model that are important for contextualisation. There’s no need to include the model (image) in your report; this should be submitted separately.
  * up to 1.5 A4 pages in your report explaining your relational model, more specifically (i) any adaptations from the conceptual/E-R model – for instance, multivalued attributes mapped as tables, many-to-many relationships mapped as tables (and necessary attributes), composite attributes, composite primary keys etc; (ii) any views and how they are structured – which attributes form the view and from which base tables they come from; (iii) any constraints related to minimum and maximum cardinalities, or optional versus mandatory participation; and (iv) any other aspects of your relational model that were adapted from the conceptual/E-R model. There’s no need to include the model (image) in your report; this should be submitted separately.
  * Up to 1 A4 page explaining any specific aspects of your database creation, such as the order in which all tables and views were created, any relaxation of foreign key constraints to allow the database to be populated with data etc. **There’s no need to include the DDL statements (`CREATE TABLE`) as they will be submitted in a separate file**.
  * Up to 1 A4 page explaining your data sources, if any. You must provide a clear explanation of any dataset used as a data source for your database and which data (attributes) were captured. You must provide links to all data sources used in your work. If you generate synthetic data, then you must comment on how each table was generated and any subsequent data processing you did to ensure the generated data was consistent/adherent to your model. You must also include any chat logs and/or source files as part of your deliverables.
  * For each use case (question 5) and trigger (question 6), you must include (i) the question number, up to 2 paragraphs explaining your rationale to solve the question, and (iii) a screenshot of the results. Make sure the results are legible (good resolution/size and clear font types). **There’s no need to include the DML statements (e.g. `SELECT/FROM/WHERE`) as they will be submitted in a separate file. You must include the result of each query in your report and any Python code, if you have use it. We won’t execute your code to assert any results. The absence of results may lead to zero marks!**
  * A **statement on the use of any generative AI tools**, as per School and course-specific policies. See [Moodle](https://moodle.lse.ac.uk/course/view.php?id=16988) for guidance.

<hr>

## Submission

This a 2-step (GitHub and Moodle) submission process:

* All files should be uploaded into your `assignment1` repository on GitHub/Classroom-50. Observe that GitHub/Classroom-50 may limit the size of each file. If you have any large files (for instance, your database file), include in your report a link to an external repository (for instance, Google Drive, Dropbox, WeTransfer) and make sure the file is accessible for download.
* **DO NOT use any other GitHub/Classroom-50 repository**, as we won’t track your submission and this will cause delays in assessing your work and providing feedback and provisional marks. When you are ready to submit, **remove any unnecessary files** on your `assignment1` repository – keep only the relevant deliverables.
* Copy the URL address of your GitHub repository, go to the submission portal on Moodle and paste it or include it on a text file. **Make sure to press Submit to complete your assignment submission**.
* **These two steps must be done by the deadline.**

<hr>

## Extension requests

You have the right to ask for an extension under some circumstances, as per LSE Extension Policy. Check [here](https://info.lse.ac.uk/current-students/services/assessment-and-results/exceptional-circumstances/extension-policy) for guidance and the necessary documents. **Please note that any extensions must be requested and approved before the deadline, so do not leave this to the last minute as it may incur late penalties being applied to your work**. You should submit your requests to Dr. Christine Yuen (BSc Data Science programme director) and Sharon To (Undergraduate Programmes Administrator) for analysis. See [here](https://www.lse.ac.uk/statistics/people) for contact details, under Academic Faculty and Professional Service Staff, respectively. If you have adjustments in place and need an extension, follow the same procedure and contact your teachers for advice.

<hr>

## Feedback and provisional marks

Feedback and provisional marks will be provided in a markdown (.md) file in your “assignment1” repository by the expected date. Please, note that we do our best to provide you with relevant and meaningful feedback by the intended deadline, but **we reserve the right to delay any feedback while any extension requests are in place. You may also note that all marks are provisional and subject to changes to comply with School and departmental policies on mark distributions and as a result of external examiners and sub-board revisions**.

<hr>
