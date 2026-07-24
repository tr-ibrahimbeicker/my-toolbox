Workflow to develop new features

This workflow consist of two branches: one that you will make incremental commits on 
and another that will only contain one commit for Pull Requests. This improves on the
developer experience, allowing for going back into the git history and doing reverts,
recovering previously working code and tracking the general evolution of a ticket.

## Prerequisites
- Python
- GitHub CLI (`gh`) already logged in
- Run the install script

This assumes you have your forked repository:
- Your repo (origin)
- TestRigor (upstream)

# New feature development
- Create a branch from the latest TestRigor master (upstream/master)
- Commit as much as you want
- When you are ready to create your Pull Request, run `squash-branch`, change the commit
message if necessary to contain the `#TR-NNN` ticket at the end. This will create a 
`<your-branch-name>-pr` branch that will be pushed to your repository.
- Open the PR with `<your-branch-name>-pr`

## Adressing PR comments
Ideally, address one comment at a time.

- Make the changes requested in the comment, don't commit yet
- Copy the comment URL from GitHub
- Run `address-review-comment <commentUrl>`. This will create a commit with
a `Adressing <commentUrl>` message and add a reply in GitHub with the link 
to the changes made. This will make easier for reviewers to identify how exactly
the change request was fulfilled.
- When all comments are addressed, run `squash-branch` again

## Taking over Codecake
- Checkout Codecake's branch
- Create your branch with a meaningful name
- Commit as much as you want
- Run `squash-branch <codecakeBranchName>`. This will squash your branch on top of the 
original Codecake branch, keeping the last message and updating the opened PR.
 Future calls will have the target saved, so next calls only need `squash-branch`.
