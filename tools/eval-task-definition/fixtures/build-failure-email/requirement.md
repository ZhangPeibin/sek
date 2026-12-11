# Build failure email

When a CI build fails on the main branch, email the people who watch the
repository. Include the build number, the commit, the branch, and a link to the
build log. Send one email per failed build, not one per job.

Later we may add Slack notifications, but not now.
