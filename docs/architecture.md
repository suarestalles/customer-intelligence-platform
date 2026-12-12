
# System Architecture

## 1. Overview

The Customer Intelligence Platform is organized as a modular analytical system that separates data ingestion, storage, transformation, analytics, machine learning, model management, API delivery, and visualization.

The architecture follows a layered approach to keep responsibilities independent and make the system easier to test, maintain, and extend.

The main technologies are:

- Python for application and pipeline development.
- DuckDB as the analytical warehouse.
- dbt for SQL-based transformations and data testing.
- Prefect for workflow orchestration.
- PySpark for distributed processing experiments.
- Scikit-learn for machine learning.
- MLflow for experiment tracking and model lifecycle management.
- FastAPI for analytical API delivery.
- Streamlit for business intelligence and visualization.

---

## 2. High-Level Architecture

```text
                    Olist Public Dataset
                             |
                             v
                    Ingestion Pipeline
                             |
                             v
                       Raw Data Layer
                             |
                             v
                       DuckDB Warehouse
                             |
                +------------+------------+
                |                         |
                v                         v
           Python Models              dbt Models
                |                         |
                +------------+------------+
                             |
                             v
                     Analytics Layer
                             |
             +---------------+---------------+
             |               |               |
             v               v               v
          Prefect          PySpark       ML Pipelines
          Flows           Processing          |
                                             v
                                         MLflow
                                             |
                                             v
                                      Model Registry
                                             |
                                             v
                                      Batch Inference
                                             |
                                             v
                                   Cluster Persistence
                                             |
                                             v
                                         FastAPI
                                             |
                                             v
                                    Streamlit Dashboard
```

The architecture contains six main areas:

1. Data ingestion and storage.
2. Data transformation and analytics.
3. Data quality and orchestration.
4. Machine learning and MLOps.
5. API and application services.
6. Dashboard and business intelligence.

---

## 3. Data Ingestion

The ingestion layer is responsible for retrieving and validating external datasets before they enter the analytical warehouse.

The current data source is the Brazilian E-Commerce Public Dataset by Olist.

Main responsibilities:

- Dataset source configuration.
- Dataset metadata management.
- File download and retry handling.
- Download validation.
- Idempotent ingestion.
- File integrity verification.
- Ingestion manifest generation.

The ingestion process uses temporary files and atomic replacement to reduce the risk of leaving incomplete datasets when a download fails.

Dataset metadata includes information such as source, format, file size, checksum, and ingestion timestamp.

The downloaded files are organized under:

```text
data/external/olist/raw/
```

The ingestion layer does not contain analytical business logic. Its responsibility is to make source data available reliably.

---

## 4. Data Warehouse

DuckDB is the central analytical database.

It provides local analytical storage and SQL execution without requiring a separately managed database server.

The warehouse separates source data from transformed analytical models through logical schemas.

### 4.1 Raw Layer

The Raw Layer contains data loaded from the original source files.

Representative tables include:

```text
raw.customers
raw.orders
raw.order_items
raw.order_payments
raw.products
```

The purpose of this layer is to preserve the source information and provide a consistent foundation for downstream transformations.

### 4.2 Staging Layer

The staging layer is managed through dbt.

Its models standardize and prepare source data for analytical transformations.

Representative models:

```text
stg_customers
stg_orders
stg_order_items
stg_order_payments
```

Staging models provide a cleaner interface to the raw data while keeping transformations relatively close to the source structure.

### 4.3 Analytics Layer

The analytical layer contains business-oriented models.

Representative models include:

```text
order_metrics
customer_metrics
customer_rfm
customer_features
customer_cohorts
```

These models consolidate source data into reusable analytical entities.

Examples:

- Order-level financial and operational metrics.
- Customer-level purchase metrics.
- RFM scores and customer segments.
- Customer feature datasets.
- Monthly customer cohort retention.

Python transformations and dbt models were reconciled to validate consistency between implementations.

The objective is to avoid silently introducing different business definitions across processing engines.

---

## 5. Analytics Engineering and Data Quality

The project uses dbt Core with DuckDB to organize SQL transformations and validate analytical models.

The dbt workflow includes:

```text
Raw Sources
    |
    v
Staging Models
    |
    v
Analytical Models
    |
    v
Data Tests
```

Data quality validation is performed at multiple levels.

Examples include:

- Table existence and population.
- Column types.
- Null constraints.
- Uniqueness.
- Composite uniqueness.
- Referential integrity.
- Non-negative financial values.
- Revenue reconciliation.
- Analytical metric consistency.
- Customer segmentation validity.

The project also compares outputs from Python and dbt implementations.

This is particularly important for analytical systems because two technically valid SQL or Python implementations can still produce different business results.

Reconciliation helps identify discrepancies caused by filters, aggregation rules, null handling, date boundaries, and join behavior.

---

## 6. Workflow Orchestration

Prefect coordinates the execution of data workflows.

The main pipeline organizes operations into sequential tasks, including:

```text
Download Dataset
       |
       v
Load Raw Data
       |
       v
Validate Raw Data
       |
       v
Build Python Analytics
       |
       v
Run dbt Models
       |
       v
Run dbt Tests
       |
       v
Validate Analytical Data
```

Each task has a defined responsibility.

The orchestration layer coordinates execution but does not replace the transformation or validation logic itself.

This separation allows individual tasks to be tested independently and the overall workflow to be executed consistently.

Additional Prefect flows support the customer clustering MLOps and batch inference workflows.

---

## 7. Distributed Processing with PySpark

PySpark was introduced to evaluate distributed analytical processing using the same source dataset and business definitions.

The project implements Spark transformations for:

- Order metrics.
- Customer metrics.
- RFM analytics.

Results were compared against DuckDB outputs to validate analytical equivalence.

The project also includes execution-time benchmarks.

For the tested Olist workload, DuckDB performed better than Spark in the measured transformations.

This result does not mean DuckDB is universally faster. It reflects the dataset size, local execution environment, query patterns, and workload used in the experiments.

The purpose of the Spark implementation is to demonstrate distributed processing knowledge and understand when a distributed engine becomes useful.

---

## 8. Marketing Analytics

The analytical models support several customer and business intelligence use cases.

### 8.1 RFM Segmentation

RFM uses three dimensions:

- Recency: time since the customer's most recent delivered purchase.
- Frequency: number of delivered purchases.
- Monetary: historical delivered purchase value.

The platform defines seven business-oriented segments:

1. Champions.
2. Loyal High Value.
3. High Value One-Time.
4. Recent One-Time Buyers.
5. At Risk High Value.
6. Low Value Inactive.
7. Other / Developing.

The segmentation is based on explicit business rules and is intended to support customer analysis and marketing decisions.

### 8.2 Customer Cohorts

Cohort analysis groups customers by their first delivered purchase month.

The model tracks subsequent customer activity by cohort period.

This supports analysis of:

- Customer retention.
- Cohort size.
- Repeat purchase behavior.
- Retention trends over time.

### 8.3 Revenue and Product Analytics

The platform also provides analytical models for:

- Order and revenue metrics.
- Product performance.
- Product category performance.
- Customer revenue contribution.
- Historical customer value.

These metrics are exposed through the API and visualized in the dashboard.

---

## 9. Machine Learning

Machine learning experiments are developed separately from the core analytical transformations.

The project explores churn prediction and customer clustering.

### 9.1 Churn Experiment

The churn experiment uses historical delivered purchase behavior to construct features and future observation labels.

The workflow includes:

```text
Delivered Purchase History
          |
          v
   Feature Engineering
          |
          v
    Temporal Dataset
          |
          v
     Train / Test
          |
          v
    Logistic Regression
          |
          v
     Model Evaluation
```

The experiment explicitly separates historical observations from future outcomes to reduce temporal data leakage.

The available dataset presents severe class imbalance and limited predictive signal.

The results were treated as an experimental finding rather than a production-ready churn solution.

No churn inference service is currently deployed.

### 9.2 Customer Clustering

The customer clustering pipeline uses customer features derived from the analytical warehouse.

The selected K-Means implementation uses:

- Recency.
- Frequency.
- Monetary value.

Frequency and monetary features are log-transformed before scaling.

The project evaluates multiple cluster configurations and uses:

- Silhouette score.
- Calinski-Harabasz score.
- Davies-Bouldin score.
- Initialization stability.
- Subsampling stability.
- Business interpretability.

The four-cluster solution was selected as the primary model based on the combined evaluation.

Cluster identifiers are arbitrary model labels. Their numerical order does not represent customer value or priority.

### 9.3 RFM and K-Means

The project compares the two segmentation approaches.

They have different purposes:

| RFM | K-Means |
|---|---|
| Rule-based | Distance-based |
| Business-defined segments | Data-driven groups |
| Explicit interpretation rules | Statistical grouping |
| Suitable for operational segmentation | Useful for exploratory analysis |

The two approaches are complementary.

RFM is retained as the primary operational segmentation, while K-Means provides additional behavioral perspectives.

---

## 10. MLOps and Model Lifecycle

MLflow manages the lifecycle of the customer clustering model.

The process includes:

```text
Feature Dataset
      |
      v
Model Training
      |
      v
Experiment Tracking
      |
      v
Model Artifact Logging
      |
      v
Model Registry
      |
      v
Candidate Validation
      |
      v
Candidate Alias Promotion
      |
      v
Batch Inference
```

### 10.1 Experiment Tracking

MLflow records:

- Experiment runs.
- Model parameters.
- Evaluation metrics.
- Model artifacts.
- Model versions.

This provides traceability between training configurations and resulting models.

### 10.2 Model Registry

The clustering model is registered using the model name:

```text
customer-clustering-kmeans
```

The candidate alias identifies the model version currently selected for candidate inference.

The alias is promoted only after the configured validation process succeeds.

### 10.3 Model Validation

The validation process checks clustering quality and stability.

Acceptance criteria include:

- Minimum silhouette score.
- Maximum Davies-Bouldin score.
- Minimum cluster size.
- Initialization stability.
- Subsampling stability.
- Expected number of clusters.

Inference consistency is also checked by comparing predictions from the registered model against the original model output.

### 10.4 Batch Inference and Persistence

The batch pipeline:

1. Resolves the candidate model from MLflow.
2. Retrieves the concrete model version and run metadata.
3. Loads the registered model.
4. Reads customer features from the analytical warehouse.
5. Generates cluster predictions.
6. Validates the output.
7. Persists customer assignments in DuckDB.

The persisted table is:

```text
analytics.customer_clusters
```

It stores the current customer cluster assignment together with model metadata.

The current implementation uses snapshot semantics: a batch execution replaces the current table contents rather than maintaining a historical prediction table.

Model version and run metadata provide traceability for the generated snapshot.

---

## 11. API Architecture

FastAPI exposes analytical models through REST endpoints.

The backend follows a layered architecture:

```text
HTTP Request
     |
     v
   Route
     |
     v
  Service
     |
     v
 Repository
     |
     v
  Database
     |
     v
   DuckDB
```

### Routes

Routes are responsible for:

- HTTP endpoint definitions.
- Query parameters.
- Request handling.
- Response models.
- Dependency injection.

### Services

Services contain application and business logic.

They coordinate repository operations and construct response data.

### Repositories

Repositories are responsible for data access.

They execute SQL queries and retrieve analytical results from DuckDB.

### Schemas

Schemas define API response structures and validation contracts.

This separation keeps HTTP concerns independent from database queries and business calculations.

### Health and Readiness

The API exposes separate endpoints for health and readiness.

- `/health/` provides a basic application health response.
- `/health/ready` checks whether the application can access the analytical database.

Readiness is important because a running process does not necessarily mean its dependencies are available.

---

## 12. Dashboard Architecture

The Streamlit dashboard consumes the FastAPI application through a dedicated API client.

```text
Streamlit Page
      |
      v
Dashboard API Client
      |
      v
   FastAPI
      |
      v
 Analytics Service
      |
      v
Analytics Repository
      |
      v
    DuckDB
```

The dashboard does not directly implement analytical SQL queries.

Its responsibilities are:

- Requesting analytical data.
- Displaying KPIs.
- Rendering charts and tables.
- Providing filters.
- Supporting customer exploration.
- Presenting cluster profiles.
- Comparing RFM and K-Means segmentation.

This keeps analytical definitions centralized in the backend and warehouse.

---

## 13. Infrastructure and Configuration

The project uses Docker and Docker Compose to run the API and dashboard as separate services.

The API exposes port `8000`.

The dashboard exposes port `8501` and communicates with the API through the internal Docker network.

The warehouse directory is mounted as persistent local storage.

Application configuration is provided through environment variables and a local `.env` file.

The `.env` file is not committed to version control.

The project includes:

- Dockerfile.
- Docker Compose configuration.
- `.dockerignore`.
- `.env.example`.
- Runtime dependency separation.
- Container health checks.
- Restart policies.

---

## 14. Continuous Integration

GitHub Actions provides automated validation for repository changes.

The CI workflow includes:

```text
Push / Pull Request
        |
        +---------------------------+
        |                           |
        v                           v
 Code Quality                  Docker Build
        |
        v
 Dependency Installation
        |
        v
 Ruff Format Check
        |
        v
 Ruff Lint
        |
        v
 MyPy
        |
        v
 Download Olist Dataset
        |
        v
 Load Raw Data
        |
        v
 Build Analytics
        |
        v
 Automated Tests
```

The quality job validates:

- Dependency lock consistency.
- Code formatting.
- Linting.
- Static type checking.
- Dataset availability through automated download.
- Raw data loading.
- Analytical model construction.
- Automated tests against the prepared analytical environment.

The Docker job validates that the application images can be built.

The local development workflow also uses pre-commit hooks to catch issues before commits.

---

## 15. Important Architectural Decisions

### DuckDB as the Analytical Warehouse

DuckDB was selected because it provides efficient local analytical SQL execution with minimal infrastructure overhead.

Benchmarks showed that it was more efficient than Spark for the tested local workload.

### dbt for SQL Transformations

dbt provides a structured way to organize SQL transformations, document analytical models, and validate data quality.

### Python and dbt Reconciliation

Equivalent analytical transformations were compared across Python and dbt to reduce the risk of inconsistent business definitions.

### PySpark as a Distributed Processing Experiment

PySpark was implemented to demonstrate distributed processing capabilities and evaluate its trade-offs rather than introduce unnecessary infrastructure.

### Churn Prediction as an Experiment

The available dataset did not provide sufficiently strong predictive results to justify presenting churn prediction as a production capability.

The project preserves this conclusion instead of overstating model performance.

### RFM and K-Means as Complementary Approaches

RFM provides interpretable business rules, while K-Means explores behavioral similarities.

Keeping both allows the platform to support operational segmentation and exploratory analysis.

### Candidate Model Validation

The clustering candidate is validated before promotion to reduce the risk of replacing the selected model with an unsuitable version.

### Snapshot-Based Cluster Persistence

The current batch process maintains one current assignment per customer.

Historical model prediction tracking can be introduced later if the business requires temporal comparison of customer assignments.

---

## 16. Current Scope and Limitations

The platform is a portfolio-oriented analytical system based on a historical public dataset.

It is not a production e-commerce platform.

Current limitations include:

- No live behavioral event ingestion.
- No CRM or marketing automation integration.
- No deployed churn prediction service.
- No predictive CLV model.
- No deployed sales forecasting model.
- No cloud production deployment.
- No multi-user authentication or authorization.
- No historical cluster snapshot management.

Future iterations may introduce event-based ingestion, campaign attribution, richer behavioral features, cloud infrastructure, and additional marketing analytics capabilities.
