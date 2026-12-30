# TripTime reference

## Which model does TripTime serve? | Selected model | What model is it?
TripTime uses hist_gradient_boosting_31, a histogram gradient boosting model trained on January 2024 taxi trips. It predicts metered trip duration in minutes.

## Why was the neural network rejected? | Why retain gradient boosting? | PyTorch comparison
The neural model missed both accuracy gates. Its June mean absolute error was 4.467 minutes versus 4.395 for refitted gradient boosting. Its P90 error was also higher, although it passed the latency gate.

## What does P90 mean? | 90th percentile error
P90 is the absolute error at or below which 90% of evaluated trips fall. A lower P90 means smaller errors at that percentile.

## Which fields are required? | Trip prediction inputs
A prediction requires pickup_zone, dropoff_zone and pickup_at. Enter the pickup zone, intended destination zone and departure time in New York local time.

## March model accuracy | How accurate is the serving model? | March MAE
The serving model had a mean absolute error of 4.118 minutes on 100,000 March 2024 trips. The median baseline had a mean absolute error of 8.365 minutes.

## How did rollback work? | Recovery time | What happened during rollback?
Restoring release A and verifying predictions took 11.42 seconds in the local replay. All ten historical predictions matched exactly after recovery.

## What is MAE? | Mean absolute error definition
Mean absolute error is the average size of the difference between predicted and actual trip duration, measured in minutes. It treats early and late estimates equally.

## How does the API handle timestamps? | Time zone
The API expects New York local time without a timezone offset. It rejects daylight saving transition dates.

## Batch size | Batch prediction limit
The batch endpoint accepts 1 to 100 trips in input order. If any trip is invalid, the API rejects the entire batch.

## How does the assistant work? | Retrieval and generation
The assistant retrieves relevant passages with MiniLM and uses FLAN-T5 Large to draft an answer. It can show the original text when a draft fails checks. Trip estimates come directly from the prediction API.

## What is TripTime about? | Project overview | What does TripTime do?
TripTime estimates how long a yellow taxi ride in New York City will take. You can try a trip in the Predictor, compare models in Evaluation, and see how the service recovered from a failure in MLOps.

## How does TripTime work? | How trip duration is predicted
You choose a pickup zone, a destination zone and a departure time. TripTime checks those inputs and works out the hour and day of the week. A model trained on past NYC taxi rides uses those time and location patterns to estimate the trip duration in minutes. It doesn't see live traffic.

## How do you measure accuracy? | Checking predictions
We compare each estimate with how long the ride actually took. If we predict 15 minutes and the ride takes 18, we're off by 3 minutes. We average those differences, counting both early and late estimates. Across 100,000 rides in March 2024, TripTime was off by about 4.12 minutes on average.
