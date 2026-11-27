from src.tools.review_tools import prepare_review


def main():
    print("=" * 50)
    print("AI CODE REVIEWER - Projet N18")
    print("=" * 50)

    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    print("\nReview ID:", state["review_id"])
    print("Base version:", state["base_path"])
    print("Head version:", state["head_path"])

    print("\nModified files:")

    for file in state["changed_files"]:
        print("-", file)

    print("\nTotal modified files:", len(state["changed_files"]))

    print("\nGit Diff:")
    print(state["diff"])

    print("\n[OK] Review data prepared successfully!")


if __name__ == "__main__":
    main()