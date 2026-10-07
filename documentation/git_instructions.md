# How to use Git & GitHub

*Documentation written by Caleb Mohan* 

*This copy is intended for use by Group 3: Muni, Sonik, Sapana, O'Jhun, Caleb*

*No part of this documentation was created or edited with any form of Generative AI.*

This documentation will describe basic operations with Git that allow for interaction with GitHub for use in the group project.

---

## 1. Adding and changing files to GitHub Repo


### Creating files

To add files to our GitHub repo, you can first create a file through your IDE, or you can do it through the terminal using the following command:
    
    touch file_name.extension

If you wish to create a directory (folder), you can do so through your IDE or through the terminal using:

    mkdir directory_name

### Tracking files with Git

When creating a file, it is a best practice to add it to tracking in the GitHub repo, known as an initial commit. This intial commit usually has nothing in it yet.

To do this, we enter the following commands in a terminal, which will be explained further:

    git add directory_name/file_name.extension

    git commit -m "Initial commit"

    git push origin branch-name

`git add` moves the change from your local machine to the staging area for commitment.

`git commit` snapshots the added file at that point in time. `-m "Initial commit"` is the commit message, a briefly worded explanation on the changes made to the file.

`git push` publishes the changes to the GitHub repo. `origin branch-name` is the branch in which the change is made public, which will be explained.

---

## 2. Branching Strategy


For this project, we will follow the GitFlow branching strategy. This strategy involves two central branches: `main` and `develop`.

`main` - Finished releases

`develop` - Developing features to programs

### Features

Changes to files are **features**. Handling features is done by creating a new feature branch for what change you want to make, done in the terminal with the following commands:

    git switch -c feature/feature-name

This creates a new feature branch and switches to the branch upon creation. Once the branch is created, implement your feature in your code, and follow the `git add, commit, push` structure from above.

Once a feature has been pushed, we must open a Pull Request to merge the changes from `feature/feature-name` to `develop`.
Group members can review the Pull Request and allow the changes to be merged to `develop`.