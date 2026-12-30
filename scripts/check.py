"""Usage: python -m scripts.check PROJECT SERVICE_ACCOUNT_EMAIL"""

import sys

from google.api_core.exceptions import PermissionDenied

from app.collector import collect
from app.graph import find_dependencies
from app.ranker import rank

SETUP = """Could not read project {project}. Nothing was checked.
Ask the project owner to run:
  gcloud services enable cloudasset.googleapis.com --project={project}
  gcloud projects add-iam-policy-binding {project} --member="TYPE:WHO_RUNS_THIS" --role="roles/cloudasset.viewer"
"""


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    project, email = sys.argv[1], sys.argv[2]
    try:
        assets, policies = collect(project)
    except PermissionDenied as error:
        print(SETUP.format(project=project))
        print(f"Google said: {error.message}")
        return 1

    impact = find_dependencies(email, assets, policies)
    if not impact.found:
        print(f"{email} is not a service account in {project}. Check the name and project.")
        return 1

    print(f"\n{len(impact.uses)} current dependencies found for {email.strip()}")
    for level, use in rank(impact.uses):
        public = ", public" if use.public else ""
        print(f"  {level:6} {use.asset_type.split('/')[-1]} {use.short_name} ({use.state}{public})")
        print(f"         evidence: {use.field}")

    if impact.unchecked:
        print("\nCOULD NOT CHECK (any of these may run as this account):")
        for item in impact.unchecked:
            print(f"  {item}")

    print("\nAccess it holds")
    for grant in impact.roles:
        print(f"  {grant.role} on {grant.resource.rsplit('/', 1)[-1]}")

    print("\nWho can act as it")
    for grant in impact.actors:
        print(f"  {grant.member} ({grant.role})")

    print(f"\nPast use (builds, old revisions, backups): {len(impact.past)}")
    print("\nNot checked: copied keys, credentials in code, other projects, "
          "roles inherited from the folder or organisation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
