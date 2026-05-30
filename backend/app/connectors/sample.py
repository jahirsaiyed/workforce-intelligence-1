"""Sample connector — bundled resumes so the platform always demos offline."""
from __future__ import annotations

from typing import Iterable

from app.connectors.base import SourceConnector, SourceDocument

_SAMPLES = [
    ("priya_sharma.txt", "Priya Sharma\nData Analyst, 4 years.\nSkills: SQL, Excel, Data Visualization, "
     "Statistics, Communication, Tableau.\nExperience: Built executive dashboards.\nEducation: B.S. Statistics."),
    ("tom_lee.txt", "Tom Lee\nCloud Engineer, 6 years.\nSkills: Cloud Computing, Networking, Linux, Security, "
     "Automation, Programming.\nExperience: Migrated infra to AWS.\nEducation: B.S. Computer Engineering."),
    ("aisha_khan.txt", "Aisha Khan\nHR Specialist, 7 years.\nSkills: Recruiting, Interviewing, Communication, "
     "HR Policy, Active Listening, Data Analysis.\nExperience: Led campus hiring.\nEducation: M.A. HR Management."),
]


class SampleConnector(SourceConnector):
    type_name = "sample"

    def is_configured(self) -> bool:
        return True

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        return [
            SourceDocument(id=f"sample_{i}", name=name, text=text, source="sample")
            for i, (name, text) in enumerate(_SAMPLES[:limit])
        ]
