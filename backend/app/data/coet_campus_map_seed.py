"""Idempotent COET Campus Map seed data and transactional loader (6 buildings, 19 floors, 165 rooms)."""

from __future__ import annotations

import os
import uuid
import xml.etree.ElementTree as ET

from flask import current_app
from sqlalchemy import func

from app.extensions import db
from app.models.campus_map import CampusBuilding, CampusFloor, CampusRoom, RoomType
from app.models.department import Department
from app.services.campus_map_service import (
    CAMPUS_MAP_SUBFOLDER,
    FLOOR_PLAN_SUBFOLDER,
    OVERVIEW_SVG_FILENAME,
)
from app.utils.audit import record_audit_log
from app.utils.uploads import extract_svg_element_ids, sanitize_svg_bytes

DEFAULT_SVG_SOURCE_DIR = os.path.join(os.path.dirname(__file__), "campus_map_svgs")
OVERVIEW_SOURCE_FILENAME = "campus_overview.svg"
REQUIRED_OVERVIEW_LANDMARK_ID = "landmark-faculty-parking"

# (code, name, campus_svg_element_id, accent_color, description)
COET_BUILDINGS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "ADMIN",
        "Administrative Block",
        "building-admin",
        "#4f46e5",
        "Central administrative block (3 floors). Contains the Central Library / COET Library on the First Floor.",
    ),
    (
        "CIVIL",
        "Civil Department",
        "building-civil",
        "#d97706",
        "Civil Engineering Department block (3 floors).",
    ),
    (
        "CSIT",
        "CS/IT Department",
        "building-csit",
        "#2563eb",
        "Computer Science & Information Technology Department block (3 floors).",
    ),
    (
        "ECE",
        "ECE Department",
        "building-ece",
        "#0d9488",
        "Electronics & Communication Engineering Department block (3 floors).",
    ),
    (
        "EEE",
        "EEE Department",
        "building-eee",
        "#059669",
        "Electrical & Electronics Engineering Department block (3 floors, including Basement 2 and Basement 1).",
    ),
    (
        "MECH",
        "Mechanical Department",
        "building-mech",
        "#ea580c",
        "Mechanical Engineering Department block (4 floors, including Basement).",
    ),
)

# (svg_filename, building_code, floor_number, label, rooms)
# Each room tuple: (room_number, display_name, room_type, svg_element_id, dept_code_hint, description)
COET_FLOOR_SPECS: tuple[
    tuple[
        str,
        str,
        int,
        str,
        tuple[tuple[str, str, RoomType, str, str | None, str | None], ...],
    ],
    ...,
] = (
    (
        "admin_0_ground.svg",
        "ADMIN",
        0,
        "Ground Floor",
        (
            ("ADMIN-0F-WC-GN", "Toilet(Gents)", RoomType.RESTROOM, "admin-0f-toilet-gents-n", None, "Upper wing, west flank."),
            ("ADMIN-0F-WC-LN", "Toilet(Ladies)", RoomType.RESTROOM, "admin-0f-toilet-ladies-n", None, "Upper wing, east flank."),
            ("ADMIN-0F-ASAP", "ASAP", RoomType.OTHER, "admin-0f-asap", None, None),
            ("ADMIN-0F-PRINT", "Print Shop", RoomType.OTHER, "admin-0f-print-shop", None, None),
            ("ADMIN-0F-UNION", "Union Room", RoomType.COMMON_ROOM, "admin-0f-union-room", None, None),
            ("ADMIN-0F-SPORTS", "Sports Room", RoomType.OTHER, "admin-0f-sports-room", None, None),
            ("ADMIN-0F-MED", "Medical counselor", RoomType.OFFICE, "admin-0f-medical-counselor", None, None),
            ("ADMIN-0F-COOP", "Cooperative Store", RoomType.OTHER, "admin-0f-cooperative-store", None, None),
            ("ADMIN-0F-WC-GE", "Toilet (Gents)", RoomType.RESTROOM, "admin-0f-toilet-gents-e", None, "Main block, east wall."),
            ("ADMIN-0F-WC-LE", "Toilet (Ladies)", RoomType.RESTROOM, "admin-0f-toilet-ladies-e", None, "Main block, east wall."),
            ("ADMIN-0F-PTA", "PTA/Bus Office", RoomType.OFFICE, "admin-0f-pta-bus-office", None, None),
            ("ADMIN-0F-TBI", "Technology Business Incubator", RoomType.OFFICE, "admin-0f-tbi", None, None),
        ),
    ),
    (
        "admin_1_first.svg",
        "ADMIN",
        1,
        "First Floor",
        (
            ("ADMIN-1F-WC-G", "Toilet(Gents)", RoomType.RESTROOM, "admin-1f-toilet-gents", None, None),
            ("ADMIN-1F-WC-L", "Toilet(Ladies)", RoomType.RESTROOM, "admin-1f-toilet-ladies", None, None),
            (
                "ADMIN-1F-LIB",
                "Central Library / COET Library",
                RoomType.LIBRARY,
                "admin-1f-central-library",
                None,
                "Located inside the Administrative Block on the First Floor. Searchable as Central Library or COET Library.",
            ),
            ("ADMIN-1F-BOARD", "Board Room", RoomType.OFFICE, "admin-1f-board-room", None, None),
            ("ADMIN-1F-TPO", "Training & Placement Office", RoomType.OFFICE, "admin-1f-tpo", None, None),
            ("ADMIN-1F-SGOU", "SGOU Exam Cell", RoomType.OFFICE, "admin-1f-sgou-exam-cell", None, None),
            ("ADMIN-1F-KTU", "KTU Exam Control Room", RoomType.OFFICE, "admin-1f-ktu-exam-control", None, None),
            ("ADMIN-1F-PRIN", "Principal Office", RoomType.OFFICE, "admin-1f-principal-office", None, None),
            ("ADMIN-1F-NCC", "NCC Office", RoomType.OFFICE, "admin-1f-ncc-office", None, None),
            ("ADMIN-1F-OFF", "Office", RoomType.OFFICE, "admin-1f-office", None, None),
            ("ADMIN-1F-ADMOFF", "Administrative Office", RoomType.OFFICE, "admin-1f-administrative-office", None, None),
        ),
    ),
    (
        "admin_2_second.svg",
        "ADMIN",
        2,
        "Second Floor",
        (
            ("ADMIN-2F-WC-G", "Toilet(Gents)", RoomType.RESTROOM, "admin-2f-toilet-gents", None, None),
            ("ADMIN-2F-WC-L", "Toilet(Ladies)", RoomType.RESTROOM, "admin-2f-toilet-ladies", None, None),
            ("ADMIN-2F-CC", "Computer Center", RoomType.LAB, "admin-2f-computer-center", None, None),
            ("ADMIN-2F-PROJ", "Project Lab", RoomType.LAB, "admin-2f-project-lab", None, None),
            ("ADMIN-2F-LANG", "Language Lab", RoomType.LAB, "admin-2f-language-lab", None, None),
        ),
    ),
    (
        "civil_0_ground.svg",
        "CIVIL",
        0,
        "Ground Floor",
        (
            ("CIVIL-0F-WC-G", "Toilet Gents", RoomType.RESTROOM, "civil-0f-toilet-gents", "CIVIL", None),
            ("CIVIL-0F-WC-L", "Toilet Ladies", RoomType.RESTROOM, "civil-0f-toilet-ladies", "CIVIL", None),
            ("CIVIL-0F-GEO", "Geotechnical Engineering Lab", RoomType.LAB, "civil-0f-geotech-lab", "CIVIL", None),
            ("CIVIL-0F-MAT", "Material Testing Lab I", RoomType.LAB, "civil-0f-material-testing-lab-1", "CIVIL", None),
            ("CIVIL-0F-FAC-AS", "Faculty (Applied Science)", RoomType.FACULTY_ROOM, "civil-0f-faculty-applied-science", None, None),
            ("CIVIL-0F-WKSP", "Civil Engineering Workshop", RoomType.LAB, "civil-0f-civil-workshop", "CIVIL", None),
            ("CIVIL-0F-ENV", "Environment Engineering Lab", RoomType.LAB, "civil-0f-env-eng-lab", "CIVIL", None),
            ("CIVIL-0F-CE4", "CE4", RoomType.CLASSROOM, "civil-0f-ce4", "CIVIL", None),
            ("CIVIL-0F-FAC-CIV", "Faculty (Civil)", RoomType.FACULTY_ROOM, "civil-0f-faculty-civil", "CIVIL", None),
        ),
    ),
    (
        "civil_1_first.svg",
        "CIVIL",
        1,
        "First Floor",
        (
            ("CIVIL-1F-WC-G", "Toilet Gents", RoomType.RESTROOM, "civil-1f-toilet-gents", "CIVIL", None),
            ("CIVIL-1F-WC-L", "Toilet Ladies", RoomType.RESTROOM, "civil-1f-toilet-ladies", "CIVIL", None),
            ("CIVIL-1F-LAB", "LAB", RoomType.LAB, "civil-1f-lab", "CIVIL", None),
            ("CIVIL-1F-SWHUB", "Software Hub/Lab", RoomType.LAB, "civil-1f-software-hub-lab", None, None),
            ("CIVIL-1F-CE2", "CE2", RoomType.CLASSROOM, "civil-1f-ce2", "CIVIL", None),
            ("CIVIL-1F-ADDWKSP", "Additional Workshop", RoomType.LAB, "civil-1f-additional-workshop", "CIVIL", None),
            ("CIVIL-1F-SURV", "Survey Lab", RoomType.LAB, "civil-1f-survey-lab", "CIVIL", None),
            ("CIVIL-1F-CE1", "CE1", RoomType.CLASSROOM, "civil-1f-ce1", "CIVIL", None),
            ("CIVIL-1F-HOD-CA", "HOD (Computer Applications)", RoomType.OFFICE, "civil-1f-hod-ca", None, None),
            ("CIVIL-1F-HOD-CIV", "HOD (Civil)", RoomType.OFFICE, "civil-1f-hod-civil", "CIVIL", None),
            ("CIVIL-1F-CE3", "CE3", RoomType.CLASSROOM, "civil-1f-ce3", "CIVIL", None),
            ("CIVIL-1F-MCA2", "Lecture hall MCA 2", RoomType.CLASSROOM, "civil-1f-lecture-hall-mca-2", None, None),
        ),
    ),
    (
        "civil_2_second.svg",
        "CIVIL",
        2,
        "Second Floor",
        (
            ("CIVIL-2F-WC-G", "Toilet Gents", RoomType.RESTROOM, "civil-2f-toilet-gents", "CIVIL", None),
            ("CIVIL-2F-WC-L", "Toilet Ladies", RoomType.RESTROOM, "civil-2f-toilet-ladies", "CIVIL", None),
            ("CIVIL-2F-SH", "Seminar Hall (Civil)", RoomType.SEMINAR_HALL, "civil-2f-seminar-hall", "CIVIL", None),
            ("CIVIL-2F-LH2", "Lecture hall 2", RoomType.CLASSROOM, "civil-2f-lecture-hall-2", None, None),
            ("CIVIL-2F-DH4", "Tutorial Hall/DH4", RoomType.CLASSROOM, "civil-2f-tutorial-hall-dh4", None, None),
            ("CIVIL-2F-MBA1", "Lecture hall MBA 1", RoomType.CLASSROOM, "civil-2f-lecture-hall-mba-1", None, None),
            ("CIVIL-2F-PRISM", "PRISM Board Room", RoomType.OFFICE, "civil-2f-prism-board-room", None, None),
            ("CIVIL-2F-REC", "Record Room", RoomType.OFFICE, "civil-2f-record-room", None, None),
            ("CIVIL-2F-MBA", "MBA", RoomType.CLASSROOM, "civil-2f-mba", None, None),
            ("CIVIL-2F-FAC-MBA", "Faculty (MBA)", RoomType.FACULTY_ROOM, "civil-2f-faculty-mba", None, None),
        ),
    ),
    (
        "csit_0_ground.svg",
        "CSIT",
        0,
        "Ground Floor",
        (
            ("CSIT-0F-WC-L", "Toilet(Ladies)", RoomType.RESTROOM, "csit-0f-toilet-ladies", None, None),
            ("CSIT-0F-WC-G", "Toilet(Gents)", RoomType.RESTROOM, "csit-0f-toilet-gents", None, None),
            ("CSIT-0F-CS-SH", "CS Seminar hall", RoomType.SEMINAR_HALL, "csit-0f-cs-seminar-hall", None, None),
            ("CSIT-0F-CS1", "CS1", RoomType.CLASSROOM, "csit-0f-cs1", None, None),
            ("CSIT-0F-FAC-CS", "Faculty (CS)", RoomType.FACULTY_ROOM, "csit-0f-faculty-cs", None, None),
            ("CSIT-0F-DSLAB", "DS Lab", RoomType.LAB, "csit-0f-ds-lab", None, None),
            ("CSIT-0F-PPLAB", "Programming paradigms lab", RoomType.LAB, "csit-0f-programming-paradigms-lab", None, None),
            ("CSIT-0F-CS2", "CS2", RoomType.CLASSROOM, "csit-0f-cs2", None, None),
            ("CSIT-0F-HOD-CS", "Faculty (CS HOD)", RoomType.OFFICE, "csit-0f-faculty-cs-hod", None, None),
        ),
    ),
    (
        "csit_1_first.svg",
        "CSIT",
        1,
        "First Floor",
        (
            ("CSIT-1F-WC-L", "Toilet(Ladies)", RoomType.RESTROOM, "csit-1f-toilet-ladies", None, None),
            ("CSIT-1F-WC-G", "Toilet(Gents)", RoomType.RESTROOM, "csit-1f-toilet-gents", None, None),
            ("CSIT-1F-NOSLAB", "NOS Lab", RoomType.LAB, "csit-1f-nos-lab", None, None),
            ("CSIT-1F-CS3", "CS3", RoomType.CLASSROOM, "csit-1f-cs3", None, None),
            ("CSIT-1F-CS6", "CS6", RoomType.CLASSROOM, "csit-1f-cs6", None, None),
            ("CSIT-1F-HOD-IT", "Faculty (IT HOD)", RoomType.OFFICE, "csit-1f-faculty-it-hod", None, None),
            ("CSIT-1F-CGLAB", "CG Lab", RoomType.LAB, "csit-1f-cg-lab", None, None),
            ("CSIT-1F-CS4", "CS4", RoomType.CLASSROOM, "csit-1f-cs4", None, None),
            ("CSIT-1F-CS5", "CS5", RoomType.CLASSROOM, "csit-1f-cs5", None, None),
            ("CSIT-1F-FAC-IT", "Faculty (IT)", RoomType.FACULTY_ROOM, "csit-1f-faculty-it", None, None),
        ),
    ),
    (
        "csit_2_second.svg",
        "CSIT",
        2,
        "Second Floor",
        (
            ("CSIT-2F-WC-L", "Toilet(Ladies)", RoomType.RESTROOM, "csit-2f-toilet-ladies", None, None),
            ("CSIT-2F-WC-G", "Toilet(Gents)", RoomType.RESTROOM, "csit-2f-toilet-gents", None, None),
            ("CSIT-2F-IT-SH", "IT Seminar hall", RoomType.SEMINAR_HALL, "csit-2f-it-seminar-hall", None, None),
            ("CSIT-2F-CS9", "CS9", RoomType.CLASSROOM, "csit-2f-cs9", None, None),
            ("CSIT-2F-CS8", "CS8", RoomType.CLASSROOM, "csit-2f-cs8", None, None),
            ("CSIT-2F-CS10", "CS10", RoomType.CLASSROOM, "csit-2f-cs10", None, None),
            ("CSIT-2F-CS7", "CS7", RoomType.CLASSROOM, "csit-2f-cs7", None, None),
            ("CSIT-2F-CS11", "CS11", RoomType.CLASSROOM, "csit-2f-cs11", None, None),
            ("CSIT-2F-CS12", "CS12", RoomType.CLASSROOM, "csit-2f-cs12", None, None),
        ),
    ),
    (
        "ece_0_ground.svg",
        "ECE",
        0,
        "Ground Floor",
        (
            ("ECE-0F-WC-L", "Toilet (Ladies)", RoomType.RESTROOM, "ece-0f-toilet-ladies", "ECE", None),
            ("ECE-0F-WC-G", "Toilet (Gents)", RoomType.RESTROOM, "ece-0f-toilet-gents", "ECE", None),
            ("ECE-0F-EC1", "EC1", RoomType.CLASSROOM, "ece-0f-ec1", "ECE", None),
            ("ECE-0F-EC2", "EC2", RoomType.CLASSROOM, "ece-0f-ec2", "ECE", None),
            ("ECE-0F-DELAB", "Digital Electronics Lab", RoomType.LAB, "ece-0f-digital-electronics-lab", "ECE", None),
            ("ECE-0F-EMBLAB", "Embedded Systems Lab", RoomType.LAB, "ece-0f-embedded-systems-lab", "ECE", None),
            ("ECE-0F-EC3", "EC3", RoomType.CLASSROOM, "ece-0f-ec3", "ECE", None),
            ("ECE-0F-FAC-W", "Faculty Room", RoomType.FACULTY_ROOM, "ece-0f-faculty-room-west", "ECE", "West side, south wing."),
            ("ECE-0F-EC4", "EC4", RoomType.CLASSROOM, "ece-0f-ec4", "ECE", None),
            ("ECE-0F-FAC-E", "Faculty Room", RoomType.FACULTY_ROOM, "ece-0f-faculty-room-east", "ECE", "East side, south wing."),
        ),
    ),
    (
        "ece_1_first.svg",
        "ECE",
        1,
        "First Floor",
        (
            ("ECE-1F-WC-L", "Toilet (Ladies)", RoomType.RESTROOM, "ece-1f-toilet-ladies", "ECE", None),
            ("ECE-1F-WC-G", "Toilet (Gents)", RoomType.RESTROOM, "ece-1f-toilet-gents", "ECE", None),
            ("ECE-1F-WKSP", "Electronics Workshop", RoomType.LAB, "ece-1f-electronics-workshop", "ECE", None),
            ("ECE-1F-BECLAB", "Basic Electronics/CircuitsLab", RoomType.LAB, "ece-1f-basic-electronics-lab", "ECE", None),
            ("ECE-1F-COMMLAB", "Communication Lab", RoomType.LAB, "ece-1f-communication-lab", "ECE", None),
            ("ECE-1F-EC6", "EC6", RoomType.CLASSROOM, "ece-1f-ec6", "ECE", None),
            ("ECE-1F-HOD", "HOD Room", RoomType.OFFICE, "ece-1f-hod-room", "ECE", None),
            ("ECE-1F-EC5", "EC5", RoomType.CLASSROOM, "ece-1f-ec5", "ECE", None),
            ("ECE-1F-FAC", "Faculty Room", RoomType.FACULTY_ROOM, "ece-1f-faculty-room", "ECE", None),
        ),
    ),
    (
        "ece_2_second.svg",
        "ECE",
        2,
        "Second Floor",
        (
            ("ECE-2F-WC-L", "Toilet (Ladies)", RoomType.RESTROOM, "ece-2f-toilet-ladies", "ECE", None),
            ("ECE-2F-WC-G", "Toilet (Gents)", RoomType.RESTROOM, "ece-2f-toilet-gents", "ECE", None),
            ("ECE-2F-DSPLAB", "DSP Lab", RoomType.LAB, "ece-2f-dsp-lab", "ECE", None),
            ("ECE-2F-SEM", "Seminar/ECS class", RoomType.SEMINAR_HALL, "ece-2f-seminar-ecs-class", "ECE", None),
            ("ECE-2F-EC8", "EC8", RoomType.CLASSROOM, "ece-2f-ec8", "ECE", None),
            ("ECE-2F-RESLAB", "Research Lab", RoomType.LAB, "ece-2f-research-lab", "ECE", None),
            ("ECE-2F-EC7", "EC7", RoomType.CLASSROOM, "ece-2f-ec7", "ECE", None),
            ("ECE-2F-EC9", "EC9", RoomType.CLASSROOM, "ece-2f-ec9", "ECE", None),
        ),
    ),
    (
        "eee_m2_basement2.svg",
        "EEE",
        -2,
        "Basement 2",
        (
            ("EEE-B2-WKSP", "Electrical Workshop", RoomType.LAB, "eee-b2-electrical-workshop", "EEE", None),
            ("EEE-B2-PHYLAB", "Physics Lab", RoomType.LAB, "eee-b2-physics-lab", None, None),
            ("EEE-B2-GCR", "Girls common room", RoomType.COMMON_ROOM, "eee-b2-girls-common-room", "EEE", None),
            ("EEE-B2-COMPLAB", "Computer Lab", RoomType.LAB, "eee-b2-computer-lab", "EEE", None),
            ("EEE-B2-SH", "Seminar Hall", RoomType.SEMINAR_HALL, "eee-b2-seminar-hall", "EEE", None),
            ("EEE-B2-EE4", "EE4", RoomType.CLASSROOM, "eee-b2-ee4", "EEE", None),
            ("EEE-B2-EE3", "EE3", RoomType.CLASSROOM, "eee-b2-ee3", "EEE", None),
            ("EEE-B2-CSLAB", "Control Systems Lab", RoomType.LAB, "eee-b2-control-systems-lab", "EEE", None),
            ("EEE-B2-WC-G", "Toilet (Gents)", RoomType.RESTROOM, "eee-b2-toilet-gents", "EEE", None),
            ("EEE-B2-WC-L", "Toilet (Ladies)", RoomType.RESTROOM, "eee-b2-toilet-ladies", "EEE", None),
        ),
    ),
    (
        "eee_m1_basement1.svg",
        "EEE",
        -1,
        "Basement 1",
        (
            ("EEE-B1-AELAB", "Analog Electronics Lab", RoomType.LAB, "eee-b1-analog-electronics-lab", "EEE", None),
            ("EEE-B1-PELAB", "Power Electronics Lab", RoomType.LAB, "eee-b1-power-electronics-lab", "EEE", None),
            ("EEE-B1-PSLAB", "Power Systems Lab", RoomType.LAB, "eee-b1-power-systems-lab", "EEE", None),
            (
                "EEE-B1-DE-MPMC",
                "Digital Electronics Lab / Microprocessors & Microcontrollers Lab",
                RoomType.LAB,
                "eee-b1-de-mpmc-lab",
                "EEE",
                "Combined room polygon matching source PDF. Searchable by either Digital Electronics Lab or Microprocessors & Microcontrollers Lab.",
            ),
            ("EEE-B1-EE2", "EE2", RoomType.CLASSROOM, "eee-b1-ee2", "EEE", None),
            ("EEE-B1-CMLAB", "Circuits & Measurements Lab", RoomType.LAB, "eee-b1-circuits-measurements-lab", "EEE", None),
            ("EEE-B1-PROJLAB", "Project Lab", RoomType.LAB, "eee-b1-project-lab", "EEE", None),
            ("EEE-B1-IEEE", "IEEE Room", RoomType.OTHER, "eee-b1-ieee-room", "EEE", None),
            ("EEE-B1-NSS", "NSS Office", RoomType.OFFICE, "eee-b1-nss-office", None, None),
            ("EEE-B1-WC-G", "Toilet (Gents)", RoomType.RESTROOM, "eee-b1-toilet-gents", "EEE", None),
            ("EEE-B1-WC-L", "Toilet (Ladies)", RoomType.RESTROOM, "eee-b1-toilet-ladies", "EEE", None),
        ),
    ),
    (
        "eee_0_ground.svg",
        "EEE",
        0,
        "Ground Floor",
        (
            ("EEE-0F-FAC", "Faculty Room", RoomType.FACULTY_ROOM, "eee-0f-faculty-room", "EEE", None),
            ("EEE-0F-IEDC", "IEDC Room", RoomType.OTHER, "eee-0f-iedc-room", None, None),
            ("EEE-0F-HOD", "HOD Room", RoomType.OFFICE, "eee-0f-hod-room", "EEE", None),
            ("EEE-0F-EE1", "EE1", RoomType.CLASSROOM, "eee-0f-ee1", "EEE", None),
            ("EEE-0F-WC-G", "Toilet (Gents)", RoomType.RESTROOM, "eee-0f-toilet-gents", "EEE", None),
            ("EEE-0F-WC-L", "Toilet (Ladies)", RoomType.RESTROOM, "eee-0f-toilet-ladies", "EEE", None),
            ("EEE-0F-VAL", "Valuation Camp", RoomType.OTHER, "eee-0f-valuation-camp", None, None),
            ("EEE-0F-AUD", "Mini Auditorium/ECE Seminar Hall", RoomType.AUDITORIUM, "eee-0f-mini-auditorium", None, "Exact source PDF label preserved inside EEE Ground Floor."),
        ),
    ),
    (
        "mech_m1_basement.svg",
        "MECH",
        -1,
        "Basement",
        (
            ("MECH-B1-DRAW", "Drawing Hall", RoomType.CLASSROOM, "mech-b1-drawing-hall", "MECH", None),
            ("MECH-B1-TT", "Table Tennis", RoomType.OTHER, "mech-b1-table-tennis", None, None),
        ),
    ),
    (
        "mech_0_ground.svg",
        "MECH",
        0,
        "Ground Floor",
        (
            ("MECH-0F-WC-L", "Toilet(Ladies)", RoomType.RESTROOM, "mech-0f-toilet-ladies", "MECH", None),
            ("MECH-0F-WC-G", "Toilet(Gents)", RoomType.RESTROOM, "mech-0f-toilet-gents", "MECH", None),
            ("MECH-0F-MATLAB", "Material Lab", RoomType.LAB, "mech-0f-material-lab", "MECH", None),
            ("MECH-0F-CONC", "Concrete lab", RoomType.LAB, "mech-0f-concrete-lab", None, None),
            ("MECH-0F-FAC", "Faculty Room", RoomType.FACULTY_ROOM, "mech-0f-faculty-room", "MECH", None),
            ("MECH-0F-HODFAC", "HOD+Faculty Room", RoomType.OFFICE, "mech-0f-hod-faculty-room", "MECH", None),
            ("MECH-0F-CADCM", "CAD/CM Lab", RoomType.LAB, "mech-0f-cad-cm-lab", "MECH", None),
            ("MECH-0F-CNC", "CNC training room", RoomType.LAB, "mech-0f-cnc-training-room", "MECH", None),
            ("MECH-0F-ME1", "ME 1", RoomType.CLASSROOM, "mech-0f-me1", "MECH", None),
        ),
    ),
    (
        "mech_1_first.svg",
        "MECH",
        1,
        "First Floor",
        (
            ("MECH-1F-WC-L", "Toilet(Ladies)", RoomType.RESTROOM, "mech-1f-toilet-ladies", "MECH", None),
            ("MECH-1F-WC-G", "Toilet(Gents)", RoomType.RESTROOM, "mech-1f-toilet-gents", "MECH", None),
            ("MECH-1F-MET", "Meterology Lab", RoomType.LAB, "mech-1f-meterology-lab", "MECH", None),
            ("MECH-1F-ME2", "ME 2", RoomType.CLASSROOM, "mech-1f-me2", "MECH", None),
            ("MECH-1F-SH1", "Seminar Hall", RoomType.SEMINAR_HALL, "mech-1f-seminar-hall-1", "MECH", "Top room of the three stacked Seminar Halls."),
            ("MECH-1F-SH2", "Seminar Hall", RoomType.SEMINAR_HALL, "mech-1f-seminar-hall-2", "MECH", "Middle room of the three stacked Seminar Halls."),
            ("MECH-1F-SH3", "Seminar Hall", RoomType.SEMINAR_HALL, "mech-1f-seminar-hall-3", "MECH", "Bottom room of the three stacked Seminar Halls."),
            ("MECH-1F-MCA-TUT", "MCA Tutorial Room", RoomType.CLASSROOM, "mech-1f-mca-tutorial-room", None, None),
            ("MECH-1F-ME3", "ME 3", RoomType.CLASSROOM, "mech-1f-me3", "MECH", None),
            ("MECH-1F-ME4", "ME 4", RoomType.CLASSROOM, "mech-1f-me4", "MECH", None),
        ),
    ),
    (
        "mech_2_second.svg",
        "MECH",
        2,
        "Second Floor",
        (
            ("MECH-2F-PRAYER", "Prayer Cell", RoomType.OTHER, "mech-2f-prayer-cell", None, None),
        ),
    ),
)


def _load_and_validate_sources(svg_source_dir: str) -> tuple[bytes, dict[str, bytes]]:
    """Read, sanitize, and verify all 20 SVG source assets before any DB or disk writes."""
    overview_path = os.path.join(svg_source_dir, OVERVIEW_SOURCE_FILENAME)
    if not os.path.isfile(overview_path):
        raise FileNotFoundError(f"Missing campus overview SVG: {overview_path}")

    with open(overview_path, "rb") as f:
        overview_clean = sanitize_svg_bytes(f.read())
    ov_ids = {item["id"] for item in extract_svg_element_ids(overview_path)}
    expected_bldg_ids = {b[2] for b in COET_BUILDINGS}
    missing_bldg_ids = expected_bldg_ids - ov_ids
    if missing_bldg_ids:
        raise ValueError(f"Overview SVG missing building IDs: {sorted(missing_bldg_ids)}")
    if REQUIRED_OVERVIEW_LANDMARK_ID not in ov_ids:
        raise ValueError(
            f"Overview SVG missing required landmark ID '{REQUIRED_OVERVIEW_LANDMARK_ID}'."
        )
    if "building-library" in ov_ids:
        raise ValueError("Overview SVG must not define a separate 'building-library' element.")

    floor_svgs: dict[str, bytes] = {}
    for fname, _, _, _, rooms in COET_FLOOR_SPECS:
        fpath = os.path.join(svg_source_dir, fname)
        if not os.path.isfile(fpath):
            raise FileNotFoundError(f"Missing floor plan SVG: {fpath}")
        with open(fpath, "rb") as f:
            clean = sanitize_svg_bytes(f.read())
        root = ET.fromstring(clean)
        svg_ids = {el.attrib["id"] for el in root.iter() if "id" in el.attrib}
        expected_room_ids = {r[3] for r in rooms}
        missing = expected_room_ids - svg_ids
        extra = svg_ids - expected_room_ids
        if missing or extra:
            raise ValueError(
                f"{fname} ID mismatch: missing={sorted(missing)}, extra={sorted(extra)}"
            )
        floor_svgs[fname] = clean

    return overview_clean, floor_svgs


def _resolve_unambiguous_department_id(dept_code: str | None) -> int | None:
    """Return a department ID only if exactly one Department row matches the code."""
    if not dept_code:
        return None
    matches = Department.query.filter(
        func.upper(Department.code) == dept_code.upper()
    ).all()
    if len(matches) == 1:
        return matches[0].id
    return None


def _atomic_write_bytes(target_dir: str, filename: str, content: bytes) -> str:
    """Write bytes via a temp file in target_dir and atomically replace filename."""
    os.makedirs(target_dir, exist_ok=True)
    tmp_path = os.path.join(target_dir, f".tmp_{uuid.uuid4().hex}.svg")
    final_path = os.path.join(target_dir, filename)
    with open(tmp_path, "wb") as f:
        f.write(content)
    try:
        os.replace(tmp_path, final_path)
    except Exception:
        if os.path.isfile(tmp_path):
            os.remove(tmp_path)
        raise
    return final_path


def seed_coet_campus_map(
    commit: bool = True,
    svg_source_dir: str | None = None,
    overwrite_svgs: bool = False,
) -> dict[str, int]:
    """Idempotently seed the 6 COET buildings, 19 floors, 165 rooms, and 20 sanitized SVGs.

    Preserves existing administrator customizations when re-run:
    - Existing buildings/floors/rooms are NOT overwritten.
    - Existing uploaded overview/floor SVG files are NOT overwritten unless overwrite_svgs=True.
    - On any failure, the DB transaction is rolled back and newly created files are deleted.
    """
    source_dir = svg_source_dir or DEFAULT_SVG_SOURCE_DIR
    overview_clean, floor_svgs = _load_and_validate_sources(source_dir)

    overview_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], CAMPUS_MAP_SUBFOLDER)
    overview_target_path = os.path.join(overview_dir, OVERVIEW_SVG_FILENAME)
    floor_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], FLOOR_PLAN_SUBFOLDER)

    stats = {
        "buildings_created": 0,
        "buildings_skipped": 0,
        "floors_created": 0,
        "floors_skipped": 0,
        "rooms_created": 0,
        "rooms_skipped": 0,
        "overview_svg_uploaded": 0,
        "floor_svgs_uploaded": 0,
    }

    # Resolve unambiguous departments once before looping
    dept_cache: dict[str, int | None] = {}
    for code in {r[4] for _, _, _, _, rooms in COET_FLOOR_SPECS for r in rooms if r[4]}:
        dept_cache[code] = _resolve_unambiguous_department_id(code)

    created_floor_files: list[str] = []
    overview_tmp_path: str | None = None
    should_install_overview = overwrite_svgs or not os.path.isfile(overview_target_path)

    try:
        # 1. Seed 6 buildings (preserve existing admin edits)
        buildings_by_code: dict[str, CampusBuilding] = {}
        for code, name, svg_id, accent_color, description in COET_BUILDINGS:
            building = CampusBuilding.query.filter(
                func.upper(CampusBuilding.code) == code.upper()
            ).first()
            if building is None:
                building = CampusBuilding(
                    code=code,
                    name=name,
                    campus_svg_element_id=svg_id,
                    accent_color=accent_color,
                    description=description,
                    is_active=True,
                )
                db.session.add(building)
                db.session.flush()
                stats["buildings_created"] += 1
            else:
                if not building.campus_svg_element_id:
                    building.campus_svg_element_id = svg_id
                stats["buildings_skipped"] += 1
            buildings_by_code[code] = building

        # 2. Seed 19 floors + stage sanitized floor plan SVGs
        floors_by_key: dict[tuple[str, int], CampusFloor] = {}
        for fname, bcode, fnum, flabel, _ in COET_FLOOR_SPECS:
            building = buildings_by_code[bcode]
            floor = CampusFloor.query.filter_by(
                building_id=building.id,
                floor_number=fnum,
            ).first()
            if floor is None:
                floor = CampusFloor(
                    building_id=building.id,
                    floor_number=fnum,
                    label=flabel,
                    is_active=True,
                )
                db.session.add(floor)
                db.session.flush()
                stats["floors_created"] += 1
            else:
                stats["floors_skipped"] += 1

            existing_file_ok = bool(
                floor.svg_filename
                and os.path.isfile(os.path.join(floor_dir, os.path.basename(floor.svg_filename)))
            )
            if overwrite_svgs or not existing_file_ok:
                stored_name = f"{uuid.uuid4().hex}.svg"
                written_path = _atomic_write_bytes(floor_dir, stored_name, floor_svgs[fname])
                created_floor_files.append(written_path)
                floor.svg_filename = stored_name
                stats["floor_svgs_uploaded"] += 1

            floors_by_key[(bcode, fnum)] = floor

        # 3. Seed 165 rooms (preserve existing admin edits)
        for _, bcode, fnum, _, rooms in COET_FLOOR_SPECS:
            floor = floors_by_key[(bcode, fnum)]
            for room_number, name, room_type, svg_elem_id, dept_hint, desc in rooms:
                existing = CampusRoom.query.filter(
                    CampusRoom.floor_id == floor.id,
                    func.lower(CampusRoom.room_number) == room_number.lower(),
                ).first()
                if existing is None:
                    room = CampusRoom(
                        floor_id=floor.id,
                        department_id=dept_cache.get(dept_hint) if dept_hint else None,
                        room_number=room_number,
                        name=name,
                        room_type=room_type,
                        svg_element_id=svg_elem_id,
                        description=desc,
                        is_active=True,
                    )
                    db.session.add(room)
                    stats["rooms_created"] += 1
                else:
                    stats["rooms_skipped"] += 1

        # 4. Stage sanitized overview SVG temp file BEFORE commit
        if should_install_overview:
            os.makedirs(overview_dir, exist_ok=True)
            overview_tmp_path = os.path.join(overview_dir, f".tmp_{uuid.uuid4().hex}.svg")
            with open(overview_tmp_path, "wb") as f:
                f.write(overview_clean)
            stats["overview_svg_uploaded"] = 1

        any_change = any(
            stats[k] > 0
            for k in (
                "buildings_created",
                "floors_created",
                "rooms_created",
                "overview_svg_uploaded",
                "floor_svgs_uploaded",
            )
        )
        audit_entry = None
        if any_change:
            audit_entry = record_audit_log(
                action="COET_CAMPUS_MAP_SEEDED",
                actor_user_id=None,
                entity_type="campus_map",
                entity_id="coet",
                details=stats,
            )

        if commit:
            db.session.commit()
        else:
            db.session.flush()
    except Exception:
        db.session.rollback()
        for fpath in created_floor_files:
            if os.path.isfile(fpath):
                os.remove(fpath)
        if overview_tmp_path and os.path.isfile(overview_tmp_path):
            os.remove(overview_tmp_path)
        raise

    # 5. Atomically activate overview SVG after DB commit succeeds
    if should_install_overview and overview_tmp_path:
        try:
            os.replace(overview_tmp_path, overview_target_path)
        except OSError:
            if os.path.isfile(overview_tmp_path):
                os.remove(overview_tmp_path)
            if commit and audit_entry is not None:
                try:
                    db.session.delete(audit_entry)
                    db.session.commit()
                except Exception:
                    db.session.rollback()
            raise

    return stats
