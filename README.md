
# Customer Intelligence Platform

An end-to-end **Marketing Analytics and Customer Intelligence Platform** built with Python, DuckDB, dbt, PySpark, Prefect, MLflow, FastAPI, and Streamlit.

The project demonstrates a complete data workflow, from raw e-commerce data ingestion to analytical modeling, customer segmentation, machine learning experimentation, model lifecycle management, API delivery, and interactive business intelligence.

**Project status:** Core development and post-M7 hardening completed. Automated tests, code quality checks, Docker builds, and GitHub Actions CI validation are passing.

---

## Overview

The platform uses the Brazilian E-Commerce Public Dataset by Olist to explore customer behavior, revenue patterns, product performance, retention, and customer segmentation.

It was developed as a portfolio project to demonstrate practical skills across:

- Data Engineering
- Analytics Engineering
- Data Quality
- Distributed Data Processing
- Marketing Analytics
- Machine Learning
- MLOps
- Backend Engineering
- Business Intelligence

The analytical workflow is:

```text
Olist Public Dataset
        |
        v
Data Ingestion
        |
        v
Raw Data Warehouse
        |
        v
DuckDB + dbt
        |
        v
Analytical Data Models
        |
        +----------------------+
        |                      |
        v                      v
   PySpark Analytics     ML Experiments
                               |
                               v
                         MLflow Tracking
                               |
                               v
                         Model Registry
                               |
                               v
                       Batch Predictions
                               |
                               v
                       DuckDB Persistence
        |                      |
        +----------+-----------+
                   |
                   v
             FastAPI
                   |
                   v
           Streamlit Dashboard
```

---

## Key Features

### Data Engineering

- Resilient dataset ingestion with retries and validation.
- Dataset metadata manifests and SHA-256 checksums.
- Raw data loading into DuckDB.
- Structured analytical warehouse schemas.
- Data quality checks and reconciliation.
- Workflow orchestration with Prefect.

### Analytics Engineering

- dbt staging and analytical models.
- SQL transformations and reusable business logic.
- Data tests and analytical contracts.
- Python and dbt reconciliation.
- Customer, order, product, and cohort metrics.

### Distributed Processing

- PySpark analytical transformations.
- Spark versus DuckDB performance benchmarks.
- Cross-engine reconciliation to validate analytical consistency.

### Marketing Analytics

- RFM customer segmentation with seven business-oriented segments.
- Customer cohort and retention analysis.
- Revenue concentration analysis.
- Historical customer value analysis.
- Product and category performance.
- Customer behavior exploration.

### Machine Learning

- Churn labeling and temporal dataset construction.
- Classification experiments using Logistic Regression.
- Model evaluation under severe class imbalance.
- K-Means customer clustering.
- Cluster profiling and stability analysis.
- RFM versus K-Means segmentation comparison.

### MLOps

- Experiment tracking with MLflow.
- Model artifact logging.
- Model registry and versioning.
- Candidate model alias management.
- Model validation before promotion.
- Inference consistency checks.
- Batch prediction persistence with model metadata.

### API and Business Intelligence

- FastAPI analytics endpoints.
- Layered architecture: routes, services, repositories, and schemas.
- Streamlit dashboard.
- Customer, cohort, revenue, product, and cluster analytics.
- Interactive cluster exploration and segmentation comparison.

---

## Technology Stack

| Area | Technologies |
|---|---|
| Language | Python 3.12 |
| Dependency management | uv |
| Data processing | Polars, Pandas, PySpark |
| Data warehouse | DuckDB |
| SQL transformation | dbt Core, dbt-duckdb |
| Orchestration | Prefect |
| Machine Learning | Scikit-learn |
| Experiment tracking | MLflow |
| API | FastAPI, Uvicorn |
| Dashboard | Streamlit |
| Validation | Pytest, Ruff, MyPy |
| Infrastructure | Docker, Docker Compose |
| CI | GitHub Actions |

---

## Data Source

The project uses the **Brazilian E-Commerce Public Dataset by Olist**.

The dataset contains information about customers, orders, products, sellers, payments, reviews, and geolocation.

Source: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)

All financial values in the source dataset are denominated in Brazilian Real (BRL).

The dataset is historical and does not represent live e-commerce activity.

---

## Architecture

The project separates ingestion, warehouse transformations, analytical processing, machine learning, API delivery, and visualization.

```text
                    External Dataset
                           |
                           v
                    Ingestion Layer
                           |
                           v
                       Raw Layer
                           |
                           v
                    DuckDB Warehouse
                           |
               +-----------+-----------+
               |                       |
               v                       v
          Python Models            dbt Models
               |                       |
               +-----------+-----------+
                           |
                           v
                   Analytics Layer
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
          Prefect       PySpark       ML Pipelines
                                         |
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

See [Architecture Documentation](docs/architecture.md) for additional details.

---

## Analytical Capabilities

### RFM Segmentation

Customers are segmented using Recency, Frequency, and Monetary metrics.

The implementation defines seven business-oriented segments:

- Champions
- Loyal High Value
- High Value One-Time
- Recent One-Time Buyers
- At Risk High Value
- Low Value Inactive
- Other / Developing

RFM provides a rule-based segmentation designed for business interpretation and marketing analysis.

### Customer Cohort Analysis

Customer cohorts are grouped by their first delivered purchase month.

The analysis evaluates customer activity over subsequent months and supports retention analysis.

### Customer Clustering

A K-Means model was developed using customer recency, frequency, and monetary features.

The selected four-cluster solution achieved:

| Metric | Result |
|---|---:|
| Number of clusters | 4 |
| Silhouette score | 0.3709 |
| Calinski-Harabasz score | 70,480.82 |
| Davies-Bouldin score | 0.7860 |
| Initialization stability (mean ARI) | 0.9888 |
| Subsampling stability (mean ARI) | 0.9943 |

The clustering solution was evaluated for interpretability, stability, and business relevance.

Cluster IDs are model-generated labels and do not represent an inherent ranking.

### RFM and K-Means Comparison

The platform compares rule-based RFM segments with distance-based K-Means clusters.

This allows customer groups to be examined from complementary perspectives:

- RFM: business-defined customer segmentation.
- K-Means: exploratory, data-driven customer grouping.

RFM remains the primary operational segmentation, while K-Means provides additional behavioral insights.

---

## Selected Business Findings

The analysis of the Olist dataset produced several relevant
customer and revenue insights.

### Revenue Concentration

- High Value One-Time and At Risk High Value customers
  represent 38.40% of analyzed customers.
- Together, these segments account for 70.02% of
  historical delivered revenue.
- This highlights the importance of understanding
  high-value customers beyond purchase frequency alone.

### Repeat Purchase Behavior

- Repeat customers generated an average historical
  delivered revenue of R$260.05.
- One-time customers generated an average of R$137.96.
- This is an observed association, not evidence that
  repeat purchases or marketing campaigns caused higher spending.

### Customer Clustering

The selected four-cluster K-Means solution demonstrated
strong stability across repeated initializations and
subsampling experiments.

- Silhouette score: 0.3709.
- Initialization stability (mean ARI): 0.9888.
- Subsampling stability (mean ARI): 0.9943.

The model provides an additional behavioral perspective
alongside the rule-based RFM segmentation.

### Predictive Modeling Findings

- Churn classification showed limited predictive signal
  under severe class imbalance.
- The naive baseline outperformed the evaluated
  alternatives in weekly sales forecasting.
- Neither experiment was presented as a production-ready
  predictive service.

These findings reflect the limitations of the available
historical dataset and help identify opportunities for
future event-based marketing analytics.

---

## Machine Learning Experiments

### Churn Prediction

A temporal churn experiment was developed using delivered purchase history.

The experiment includes:

- Historical feature construction.
- Future observation windows.
- Temporal train/test separation.
- Leakage prevention considerations.
- Logistic Regression evaluation.
- Precision-recall analysis.

The dataset presented a severe class imbalance and limited predictive signal.

The experiment was intentionally documented as an analytical finding rather than presented as a production-ready predictive model.

No churn prediction service is currently deployed.

### Customer Lifetime Value

Historical customer value and repeat-purchase behavior were analyzed.

The available dataset supports historical revenue-based analysis, but does not provide sufficient evidence for a reliable predictive CLV model based on customer profitability.

### Sales Forecasting

Weekly sales forecasting experiments compared simple baselines with alternative approaches.

The naive baseline performed better than the evaluated alternatives in the tested period.

No forecasting model is deployed.

---

## MLOps and Model Lifecycle

The customer clustering pipeline uses MLflow to manage:

- Experiments and runs.
- Model artifacts.
- Evaluation metrics.
- Model versions.
- Registry aliases.
- Candidate validation.
- Batch inference metadata.

The candidate model is validated before promotion.

Batch predictions are persisted in DuckDB with model version and run metadata, allowing the resulting customer assignments to be traced to the model that generated them.

---

## API

The FastAPI application exposes analytical capabilities through REST endpoints.

Interactive documentation:

```text
http://localhost:8000/docs
```

Main endpoint groups include:

| Resource | Endpoint |
|---|---|
| Health | `/health/` |
| Readiness | `/health/ready` |
| KPIs | `/api/v1/analytics/kpis` |
| Revenue | `/api/v1/analytics/revenue` |
| Customers | `/api/v1/analytics/customers` |
| Customer details | `/api/v1/analytics/customer/{customer_id}` |
| Customer segments | `/api/v1/analytics/segments` |
| Cohorts | `/api/v1/analytics/cohorts` |
| Products | `/api/v1/analytics/products` |
| Product categories | `/api/v1/analytics/products/categories` |
| Clusters | `/api/v1/analytics/clusters` |
| Customer cluster | `/api/v1/analytics/customer/{customer_id}/cluster` |
| Cluster customers | `/api/v1/analytics/clusters/{cluster_id}/customers` |
| Segmentation comparison | `/api/v1/analytics/segmentation/comparison` |
| Segmentation profiles | `/api/v1/analytics/segmentation/profiles` |

---

## Dashboard

The Streamlit dashboard consumes the Analytics API and provides interactive analytical views.

Current pages include:

- Overview and KPIs.
- Customer analytics.
- Product analytics.
- Customer cohorts.
- Customer clustering.
- RFM and K-Means comparison.

The clustering page provides cluster distribution, profile metrics, customer exploration, pagination, and segmentation comparisons.

---

## Running the Project

### Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Docker Desktop and Docker Compose
- Java 17 for local PySpark execution

### Clone the repository

```bash
git clone https://github.com/suarestalles/customer-intelligence-platform.git
cd customer-intelligence-platform
```

### Install dependencies

```bash
uv sync
```

### Configure environment

```bash
cp .env.example .env
```

Review the environment variables before running the application.

### Download the dataset

```bash
uv run python scripts/download_dataset.py
```

### Run the data pipeline

```bash
uv run python scripts/run_pipeline.py
```

The pipeline performs ingestion, raw data validation, analytical transformations, and dbt execution.

### Run the application with Docker

Ensure the warehouse has been initialized before starting the API and dashboard.

```bash
docker compose build
docker compose up -d
```

Access the services:

| Service | URL |
|---|---|
| API | http://localhost:8000 |
| Swagger | http://localhost:8000/docs |
| Dashboard | http://localhost:8501 |
| API health | http://localhost:8000/health/ |
| API readiness | http://localhost:8000/health/ready |

Stop the containers:

```bash
docker compose down
```

---

## Running Tests and Quality Checks

Run the complete test suite:

```bash
uv run pytest -v
```

Check formatting:

```bash
uv run ruff format --check .
```

Run lint:

```bash
uv run ruff check .
```

Run type checking:

```bash
uv run mypy app pipelines scripts dashboard
```

Validate dependency lock consistency:

```bash
uv lock --check
```

The GitHub Actions workflow runs automated tests, formatting checks, linting, type checking, and Docker image builds.

---

## Project Structure

```text
customer-intelligence-platform/
├── app/                  # FastAPI application
├── dashboard/            # Streamlit dashboard
├── dbt/                  # dbt project and SQL models
├── pipelines/
│   ├── ingestion/        # Dataset ingestion
│   ├── analytics/        # Analytical transformations
│   ├── warehouse/        # DuckDB configuration and loading
│   ├── quality/          # Data quality framework
│   ├── orchestration/    # Prefect flows
│   └── ml/               # ML, clustering, and MLOps
├── scripts/              # Execution scripts
├── tests/                # Automated tests
├── docs/                 # Technical documentation
├── data/                 # Local datasets and warehouse
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

Generated datasets, local databases, model artifacts, and secrets are excluded from version control.

---

## Development Milestones

| Milestone | Scope | Status |
|---|---|---|
| M1 | Data Pipeline Reliability | Completed |
| M2 | Data Warehouse and Analytics Engineering | Completed |
| M3 | Data Quality and Prefect Orchestration | Completed |
| M4 | PySpark and Distributed Processing | Completed |
| M5 | Machine Learning and Marketing Analytics | Completed |
| M6 | MLOps and Model Lifecycle | Completed |
| M7 | API, Dashboard and BI | Completed |
| Post-M7 | Repository hygiene, Docker, CI and documentation | Completed |

---

## Key Engineering Decisions

Some important decisions made during development:

- DuckDB was retained as the analytical warehouse after benchmarks showed strong performance for this dataset and workload.
- Python and dbt transformations were reconciled to verify analytical consistency.
- PySpark was evaluated as a distributed processing option rather than assumed to be faster for a local dataset.
- Churn prediction was treated as an experiment because the available historical data and class imbalance limited predictive performance.
- RFM and K-Means were kept as complementary segmentation approaches.
- The four-cluster K-Means solution was selected based on stability and interpretability, not only a single clustering metric.
- Model promotion requires validation before assigning the candidate alias.
- Batch predictions include model metadata for traceability.

---

## Limitations and Future Work

The platform is an analytical portfolio project built on a historical public dataset.

Current limitations include:

- No live e-commerce event stream.
- No production customer identity or CRM integration.
- No deployed churn prediction service.
- No predictive CLV model.
- No deployed sales forecasting model.
- No cloud production deployment.
- No authentication or multi-user authorization layer.

Future work may explore event-driven ingestion, campaign attribution, richer behavioral data, cloud deployment, and additional marketing analytics use cases.

---

## License

This project is licensed under the MIT License. See [LICENSE.md](LICENSE.md).
