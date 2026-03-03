# TIPS 

## Handling high volume of jobs
- The slurm manager of the CLAIX cluster can crash when you submit hundreds and thousands of jobs all in one go (which is the default setting in your config.yaml file in ~/.jfremote unless you provide additional tags)
- What helps is the specification of:
```
workers:
  example_worker:
    max_jobs: 200
    timeout_execute: 120
runner:
  delay_checkout: 30
  delay_check_run_status: 60
```
- This delay will help slurm not to get overwhelmed with the number of jobs being submitted to the queue at once.
- A key indication of slurm becoming overwhelmed is if you run `squeue -u <TIM_ID>` and it lags for a very long time and/or says there is a timeout error after 