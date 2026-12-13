---
"practice-workspace": patch
---

The Store keeps one Evidence reading record per Student: a Reading Day level for each point, with its reason and whether it is proven or declared and not verified, a Provisional Band for each Competency, whether it is proposed or validated, and the frozen readings it rests on. The Instructor writes it with `python -m app.posting records FOLDER`, one file per Student, as for question sets. No Student sees it, and an Instance does not read it yet.

**For a Course:** a new kind of Store entry, `evidence-record`, and a new folder on the data branch, `frozen-readings/`, which a Student's first record writes once. Nothing stored before changes. Before writing the first records, run `python -m app read-repositories` after the Reading Day: a Student with no stored reading of a repository they declared, or with one last checked before the Reading Day, is refused by name, unless their record names a copied reading. A proposed record never replaces a validated one.
