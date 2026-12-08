"""
Seed the Animal Shelter Management System database with demo data.

Run:  python3 seed.py
- Creates shelter.db from schema.sql (deletes any existing one).
- Creates an admin account: admin@shelter.local / admin123
- Creates 4 demo students (password student123 for all of them).
- Creates 12 animals (6 dogs, 4 cats, 1 rabbit, 1 parrot) with a mix of
  statuses: 6 available, 2 adopted, 2 foster, 2 medical hold.
- Seeds 7 adoption applications (4 pending, 2 approved, 1 rejected),
  10 medical records and 6 staff/volunteers.
"""
import os
import sqlite3

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "shelter.db")


def seed():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    db = sqlite3.connect(DB_PATH)
    with open(os.path.join(BASE_DIR, "schema.sql")) as f:
        db.executescript(f.read())

    users = [
        ("Admin", "admin@shelter.local", "admin123", 1),
        ("Ayesha Khan", "ayesha@student.uol.edu.pk", "student123", 0),
        ("Bilal Ahmed", "bilal@student.uol.edu.pk", "student123", 0),
        ("Hira Fatima", "hira@student.uol.edu.pk", "student123", 0),
        ("Danish Ali", "danish@student.uol.edu.pk", "student123", 0),
    ]
    for name, email, password, is_admin in users:
        db.execute(
            "INSERT INTO users (name, email, password_hash, is_admin) VALUES (?, ?, ?, ?)",
            (name, email, generate_password_hash(password), is_admin),
        )
    db.commit()
    user_id = {row[1]: row[0] for row in db.execute("SELECT id, email FROM users")}

    # (name, species, breed, age, gender, health, vaccination,
    #  intake date, status, description)
    animals = [
        ("Sheru", "dog", "Desi (Indigenous)", 2.0, "male",
         "Healthy", "vaccinated", "2026-10-05", "available",
         "A brave, loyal street rescue found near Liberty Market. Loves long "
         "walks, guards the gate, and is great with children."),
        ("Moti", "dog", "Labrador Retriever", 1.5, "female",
         "Healthy", "vaccinated", "2026-10-12", "available",
         "Gentle and playful, Moti was surrendered when her family moved abroad. "
         "House-trained and knows basic commands."),
        ("Billi", "cat", "Persian", 3.0, "female",
         "Healthy", "vaccinated", "2026-09-28", "available",
         "A calm, fluffy Persian who spends her days on the sunny windowsill. "
         "Litter-trained and happiest in a quiet home."),
        ("Tommy", "dog", "German Shepherd", 4.0, "male",
         "Recovering from leg injury", "vaccinated", "2026-11-02", "medical hold",
         "A strong, intelligent shepherd rescued after a road accident. His leg "
         "is healing well — he needs rest and short walks for now."),
        ("Coco", "cat", "Siamese", 1.0, "female",
         "Healthy", "partially vaccinated", "2026-11-15", "available",
         "A talkative little Siamese kitten who follows people around the shelter "
         "and chirps at birds through the window."),
        ("Simba", "cat", "British Shorthair", 2.5, "male",
         "Healthy", "vaccinated", "2026-10-20", "adopted",
         "A chunky, confident boy with a lion's attitude. Adopted by the Ahmed "
         "family in November — he now rules their living room."),
        ("Luna", "dog", "Golden Retriever", 0.8, "female",
         "Healthy", "partially vaccinated", "2026-11-20", "available",
         "An eight-month-old golden puppy, all wagging tail and muddy paws. "
         "Needs a family with time for training and play."),
        ("Bruno", "dog", "Bulldog", 5.0, "male",
         "Healthy, mild skin allergy", "vaccinated", "2026-09-15", "foster",
         "A wrinkly old gentleman who snores loudly and loves naps. Currently in "
         "foster care with the Khan family while he waits for a forever home."),
        ("Chintu", "rabbit", "Holland Lop", 1.0, "male",
         "Healthy", "not vaccinated", "2026-11-10", "available",
         "A soft, floppy-eared rabbit who loves carrots and gentle handling. "
         "Best suited to a calm home with older children."),
        ("Mithu", "parrot", "Ring-necked Parakeet", 2.0, "male",
         "Healthy", "not vaccinated", "2026-10-25", "foster",
         "A bright green talker who says 'Mithu, Mithu!' and wolf-whistles. "
         "In foster care with an experienced bird keeper."),
        ("Kalu", "cat", "Desi", 0.5, "male",
         "Underweight, on recovery diet", "not vaccinated", "2026-11-28", "medical hold",
         "A tiny black kitten found weak and hungry behind a hostel. He is "
         "gaining weight fast and purrs the moment anyone picks him up."),
        ("Rani", "dog", "Poodle", 3.5, "female",
         "Healthy", "vaccinated", "2026-08-30", "adopted",
         "A smart, curly-coated poodle who learned to fetch in a week. Adopted "
         "by the Fatima family in October."),
    ]
    for (name, species, breed, age, gender, health, vacc,
         intake, status, desc) in animals:
        db.execute(
            "INSERT INTO animals (name, species, breed, age_years, gender, "
            "health_status, vaccination_status, intake_date, status, description, added_by) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (name, species, breed, age, gender, health, vacc,
             intake, status, desc, user_id["admin@shelter.local"]),
        )
    db.commit()
    animal_id = {row[1]: row[0] for row in db.execute("SELECT id, name FROM animals")}

    # (user email, animal, applicant name, phone, address, reason, status)
    applications = [
        ("ayesha@student.uol.edu.pk", "Sheru", "Ayesha Khan", "0301-2345678",
         "House 12, Street 4, Gulberg III, Lahore",
         "We lost our old dog last year and the house feels empty. Sheru looks "
         "brave and gentle — we have a big lawn and time for daily walks.", "pending"),
        ("bilal@student.uol.edu.pk", "Luna", "Bilal Ahmed", "0321-9876543",
         "Flat 7, Askari 11, Lahore",
         "I work from home and want a companion. I have raised a golden before "
         "and can give Luna the training and playtime a puppy needs.", "pending"),
        ("hira@student.uol.edu.pk", "Coco", "Hira Fatima", "0333-4567890",
         "House 45, Model Town, Lahore",
         "I live in a flat and a cat suits my home. Coco looks curious and "
         "affectionate — I am home most evenings and can care for her.", "pending"),
        ("danish@student.uol.edu.pk", "Moti", "Danish Ali", "0345-1122334",
         "House 9, DHA Phase 5, Lahore",
         "My family wants a friendly family dog. Moti is house-trained and good "
         "with children, which is exactly what we need.", "pending"),
        ("ayesha@student.uol.edu.pk", "Simba", "Ayesha Khan", "0301-2345678",
         "House 12, Street 4, Gulberg III, Lahore",
         "Simba's calm nature fits our quiet home. We have a sunny room ready "
         "for him with a scratching post and a soft bed.", "approved"),
        ("hira@student.uol.edu.pk", "Rani", "Hira Fatima", "0333-4567890",
         "House 45, Model Town, Lahore",
         "Rani is intelligent and my mother has always wanted a poodle. We have "
         "a fenced garden and previous dog experience.", "approved"),
        ("bilal@student.uol.edu.pk", "Bruno", "Bilal Ahmed", "0321-9876543",
         "Flat 7, Askari 11, Lahore",
         "I applied for Bruno, but my building does not allow large dogs, so I "
         "had to withdraw — the application was declined.", "rejected"),
    ]
    for email, animal, name, phone, address, reason, status in applications:
        db.execute(
            "INSERT INTO applications (user_id, animal_id, applicant_name, phone, "
            "address, reason, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id[email], animal_id[animal], name, phone, address, reason, status),
        )
    db.commit()

    # (animal, date, treatment, vet, notes)
    medical = [
        ("Tommy", "2026-11-03", "Leg fracture treatment — splint applied",
         "Dr. Sana Iqbal", "Hit by a car. Splint to stay on for 4 weeks, no jumping."),
        ("Tommy", "2026-11-18", "Follow-up X-ray and dressing change",
         "Dr. Sana Iqbal", "Fracture healing well. Short leashed walks only."),
        ("Tommy", "2026-11-02", "Rabies + DHPP vaccination",
         "Dr. Sana Iqbal", "Vaccinated on intake."),
        ("Kalu", "2026-11-29", "Deworming and recovery diet started",
         "Dr. Ahmed Raza", "Severely underweight on arrival. High-protein food, small meals."),
        ("Kalu", "2026-12-03", "Weight check and vitamin supplement",
         "Dr. Ahmed Raza", "Gained 120g in 4 days. Continue diet, recheck in a week."),
        ("Sheru", "2026-10-06", "Rabies + DHPP vaccination",
         "Dr. Sana Iqbal", "Vaccinated a day after intake. No reaction."),
        ("Moti", "2026-10-13", "General health check and vaccination",
         "Dr. Ahmed Raza", "Fully healthy. Booster due October 2027."),
        ("Luna", "2026-11-21", "First puppy vaccinations (DHPP)",
         "Dr. Sana Iqbal", "Second dose due 12 December 2026."),
        ("Bruno", "2026-09-20", "Skin allergy treatment — medicated shampoo",
         "Dr. Ahmed Raza", "Mild allergy, managed with weekly baths and diet."),
        ("Coco", "2026-11-16", "First vaccinations (FVRCP)",
         "Dr. Sana Iqbal", "Second dose due 7 December 2026."),
    ]
    for animal, date, treatment, vet, notes in medical:
        db.execute(
            "INSERT INTO medical_records (animal_id, record_date, treatment, vet, notes) "
            "VALUES (?, ?, ?, ?, ?)",
            (animal_id[animal], date, treatment, vet, notes),
        )
    db.commit()

    staff = [
        ("Fiza Naeem", "Shelter Manager", "0300-1112233", "fiza@student.uol.edu.pk",
         "Morning", 0),
        ("Daniyal Abbas", "Animal Caretaker", "0301-4455667", "daniyal@student.uol.edu.pk",
         "Morning", 0),
        ("Areeba Khan", "Veterinary Assistant", "0322-7788990", "areeba@student.uol.edu.pk",
         "Evening", 0),
        ("Hammad Sheikh", "Adoption Coordinator", "0334-2233445", "hammad@student.uol.edu.pk",
         "Morning", 0),
        ("Nishwa Javed", "Volunteer — Weekend Feeding", "0345-6677889", "nishwa@student.uol.edu.pk",
         "Evening", 1),
        ("Ahsan Raza", "Volunteer — Dog Walking", "0312-9900112", "ahsan@student.uol.edu.pk",
         "Morning", 1),
    ]
    for name, role, phone, email, shift, is_vol in staff:
        db.execute(
            "INSERT INTO staff (name, role, phone, email, shift, is_volunteer) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (name, role, phone, email, shift, is_vol),
        )
    db.commit()
    db.close()
    print("Seeded: 5 users (1 admin), 12 animals (6 available, 2 adopted, "
          "2 foster, 2 medical hold), 7 applications (4 pending, 2 approved, "
          "1 rejected), 10 medical records, 6 staff/volunteers.")
    print("Admin login: admin@shelter.local / admin123")
    print("Student login: ayesha@student.uol.edu.pk / student123 (and bilal, hira, danish)")


if __name__ == "__main__":
    seed()
