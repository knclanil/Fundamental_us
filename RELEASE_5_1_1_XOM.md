# 5.1.1 XOM identity hotfix

Use the user-supplied fixed XOM CIK 0002115436 in the five-company pilot. Keep the SEC ticker mapping guard enabled. No automatic CIK migration or predecessor history stitching is introduced. Legacy tests for the old CIK remain unchanged. Live SEC coverage and identity must be validated by the workflow; a new registrant may lack five years of history. No database migration or workflow changes.
