from pipelines.orchestration.flows import customer_intelligence_pipeline


def main() -> None:
    report = customer_intelligence_pipeline()

    print("\nPipeline report:")
    for key, value in report.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
