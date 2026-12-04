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

This creates a new feature branch and switches to the branch upon creation. Once the branch is created, implement your feature in your code, and enter the following in your IDE terminal to add the changes to GitHub:

    git add directory_name/file_name.extension

    git commit -m "Brief description of change made" -m "Optional secondary message for longer descriptions"

    git push origin feature/feature_name

Once a feature has been pushed, we then open a Pull Request to merge the changes from `feature/feature-name` to `develop`.
Group members can review the Pull Request and allow the changes to be merged to `develop`.

---

## 3. Pull Requests (PRs)

Pull Requests simply compare and merge changes from one branch to another. This will be useful when implementing features into `develop`, and requires peer review from at least 1 person in the group. 

To start a Pull Request, go to the GitHub web UI, go to the group project repo, and go to the Pull Requests tab. Then, click *New Pull Request*, which will bring you to this interface:

![Open PR Interface](/documentation/images/GitHub_PR_Compare.png)

The base of the comparison is the branch you want to merge changes to, and compare is the branch from which to retrieve changes.
For example, opening a PR for merging a completed version of a program from `develop` to `main` looks like:

![Compare Branches Menu](/documentation/images/GitHub_PR_develop_main_example.png)

Changes made to files will also be available for you to view before creating your PR below.
