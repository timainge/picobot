"""Tests for T6: WorkspaceGit stop hook methods."""



def test_has_uncommitted_changes_clean(tmp_path):
    import subprocess

    from picobot.workspace.tracker import WorkspaceGit
    subprocess.run(["git", "init"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, capture_output=True)
    (tmp_path / "initial.txt").write_text("hi")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=tmp_path, capture_output=True)
    git = WorkspaceGit(tmp_path)
    assert git.has_uncommitted_changes() is False


def test_has_uncommitted_changes_dirty(tmp_path):
    import subprocess

    from picobot.workspace.tracker import WorkspaceGit
    subprocess.run(["git", "init"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, capture_output=True)
    (tmp_path / "initial.txt").write_text("hi")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=tmp_path, capture_output=True)
    (tmp_path / "new.txt").write_text("new")
    git = WorkspaceGit(tmp_path)
    assert git.has_uncommitted_changes() is True


def test_list_changed_files(tmp_path):
    import subprocess

    from picobot.workspace.tracker import WorkspaceGit
    subprocess.run(["git", "init"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, capture_output=True)
    (tmp_path / "initial.txt").write_text("hi")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=tmp_path, capture_output=True)
    (tmp_path / "new.txt").write_text("new")
    git = WorkspaceGit(tmp_path)
    files = git.list_changed_files()
    assert any("new.txt" in f for f in files)


def test_commit_all_alias(tmp_path):
    import subprocess

    from picobot.workspace.tracker import WorkspaceGit
    subprocess.run(["git", "init"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, capture_output=True)
    (tmp_path / "file.txt").write_text("hello")
    git = WorkspaceGit(tmp_path)
    sha = git.commit_all("test commit")
    assert sha is not None


def test_has_uncommitted_no_git(tmp_path):
    """Returns False gracefully when git isn't initialised."""
    from picobot.workspace.tracker import WorkspaceGit
    git = WorkspaceGit(tmp_path)
    # Should not raise, just return False
    assert git.has_uncommitted_changes() is False
