# Shared library maintenance

When a consumer identifies a workflow defect, diagnose it at the layer that owns the behavior. Reproduce shared behavior through the pinned CLI or documented API using a synthetic fixture. Fix it here, validate the regression through the same entry point, and update the CLI, format or skill documentation if the contract changed. Publish the focused fix to the shared repository and verify the exact revision.

Review every known consumer after an upstream fix. Record its pin, whether the change applies, and the result of its compatibility check. For consumers that need the fix, exercise their normal command using the new pin, then update and verify their dependency. For a deferred adoption, record the reason and the evidence needed to resume it. Keep adapter and catalog fixes in the project that owns those records.

Use synthetic examples in this repository. A consumer can stress-test the library against its own catalog locally and report a minimal generic reproduction. Use Git history for package changes and keep consumer-specific histories in those projects.

Run the local library checks using `python -m unittest discover -s tests` after installing the package. Verify the pinned installation and normal consumer entry points when changing the CLI, record format or other documented interface.
