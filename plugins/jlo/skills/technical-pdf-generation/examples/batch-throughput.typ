#set document(
  title: "Finding a batch pipeline's bottleneck",
  description: "An introductory worked example using hypothetical processing capacities.",
)
#set page(paper: "us-letter", margin: 0.75in, numbering: "1")
#set text(lang: "en", size: 12pt)

= Finding a batch pipeline's bottleneck

*For first-time data pipeline operators.* Consider a pipeline that first checks
records, then groups them into batches. A stage's _capacity_ is the maximum rate
at which it can process records under the stated conditions. The _bottleneck_
is the stage that limits the rate of the whole pipeline.

#figure(
  image(
    "batch-pipeline.svg",
    width: 100%,
    alt: "Records flow from input through validation (120 records per minute) and aggregation (80 records per minute), then to output. Aggregation has the lower capacity.",
  ),
  caption: [Each output record must pass both stages. The capacities are
    hypothetical; the arrows indicate the direction of records.],
)

== Worked example

Assume the stages can work concurrently at constant rates, without losses,
and with enough input and intermediate buffering to keep aggregation busy
after startup. The two capacities are 120 and 80 records per minute,
respectively. Since every record needs both stages, the sustained output rate
is bounded by the smaller capacity:

$ min(120, 80) = 80 " records/min". $

As a cross-check, in 15 seconds (one-quarter of a minute), validation can
handle 30 records and aggregation can handle 20. The latter gives
$20 times 4 = 80$ records/min. Making validation faster alone would not raise
that bound.

== What to measure in practice

This is a capacity model, not an observed throughput. Bursty arrivals,
downtime, and batch delays can lower measured output. Count completed records
over an interval long enough to include several batches before comparing the
observed rate to the bound.
