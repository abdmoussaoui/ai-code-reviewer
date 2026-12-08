
# Experimental Evaluation Analysis

## 1. Objective

Evaluate the ability of the multi-agent AI Code Reviewer
to detect controlled regressions introduced into SmartShop.

## 2. Experimental Results

- Experiments validated: 5/5
- Expected findings: 18
- Matched findings: 18
- Additional findings: 4
- Missed findings: 0
- Total detected findings: 22

## 3. Evaluation Metrics

- Target-based precision: 81.82%
- Recall: 100%
- F1-score: 90.00%

These metrics are calculated against the predefined
experimental findings.

Additional findings are treated as unmatched observations
for this calculation, not necessarily as false positives.

## 4. Findings by Category

| Category | Findings |
|----------|---------:|
| Architecture | 2 |
| Technical debt | 6 |
| Security | 14 |
| Total | 22 |

## 5. Main Observations

- All predefined architectural regressions were detected.
- All predefined technical debt regressions were detected.
- All five targeted security patterns were detected.
- Combined regressions were successfully identified.
- The clean modification produced no findings.
- The multi-agent workflow generated structured reports.
- Human review was requested when appropriate.

## 6. Additional Findings

Bandit produced two additional observations:

- B403: Import of the pickle module.
- B607: Starting a process with a partial executable path.

These observations appeared in EXP-03 and EXP-04.

Their presence does not establish exploitability.

## 7. Agentic Verification

The feedback workflow successfully executed targeted
verification when required.

However, automatic verification did not resolve every
security observation.

The no_progress routing status prevented unnecessary
verification cycles.

Unsupported or inconclusive findings remained available
for human review.

## 8. Limitations

- Evaluation was performed on a controlled demonstration project.
- Some regression patterns were repeated in EXP-04.
- Results cannot establish general detection accuracy.
- Static analysis cannot guarantee the absence of vulnerabilities.
- Targeted verification supports a limited number of rules.
- Execution times depend on the environment and tool startup.
- EXP-04 execution time is unavailable.
- The recorded execution times are not a controlled benchmark.

## 9. Conclusion

The five controlled experiments demonstrate the functional
ability of the system to detect architectural regressions,
technical debt and potentially unsafe security patterns.

The results also demonstrate the usefulness of multi-agent
coordination, conditional verification, structured reporting
and human review.

Broader evaluation on independent repositories is required
to establish generalizability.
