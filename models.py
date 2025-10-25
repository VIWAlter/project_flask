from datetime import datetime, time, date
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()



class User(db.Model):
    """Модель пользователя."""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    regular_lessons = db.relationship('RegularLesson', backref='teacher', lazy=True)
    workshops = db.relationship('Workshop', backref='teacher', lazy=True)
    students = db.relationship('Student', backref='teacher', lazy=True)
    lesson_records = db.relationship('LessonRecord', backref='teacher', lazy=True)
    grades = db.relationship('Grade', backref='teacher', lazy=True)
    student_details = db.relationship('StudentDetail', backref='teacher', lazy=True)
    salary_calculations = db.relationship('SalaryCalculation', backref='teacher', lazy=True)
    groups = db.relationship('Group', backref='teacher', lazy=True)


class RegularLesson(db.Model):
    """Класс для постоянного урока."""
    __tablename__ = 'regular_lessons'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    offline_school = db.Column(db.String(100), nullable=False)
    weekday = db.Column(db.Integer, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    students = db.relationship('Student', backref='lesson', lazy=True)
    records = db.relationship('LessonRecord', backref='lesson', lazy=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('groups.id'), nullable=False)

    def is_today(self):
        """Проверяет, проходит ли этот урок сегодня."""
        return self.weekday == datetime.now().weekday()

    def is_on_date(self, target_date):
        """Проверяет, проходит ли урок на указанную дату."""
        return self.weekday == target_date.weekday()

    def get_weekday_name(self):
        """Возвращает название дня недели."""
        days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
        return days[self.weekday] if 0 <= self.weekday < 7 else "Неизвестно"

class Workshop(db.Model):
    """Класс для разового мастер-класса."""
    __tablename__ = 'workshops'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    offline_school = db.Column(db.String(100), nullable=False)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    students = db.relationship('Student', backref='workshop', lazy=True)
    records = db.relationship('LessonRecord', backref='workshop', lazy=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    def is_today(self):
        """Проверяет, проходит ли этот мастер-класс сегодня."""
        return self.date == date.today()

    def is_on_date(self, target_date):
        """Проверяет, проходит ли мастер-класс на указанную дату."""
        return self.date == target_date

class Student(db.Model):
    """Ученик."""
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('groups.id'), nullable=False)
    
    # Эти поля теперь опциональны (можно оставить для обратной совместимости)
    regular_lesson_id = db.Column(db.Integer, db.ForeignKey('regular_lessons.id'), nullable=True)  # ← nullable=True
    workshop_id = db.Column(db.Integer, db.ForeignKey('workshops.id'), nullable=True)
    
    grades = db.relationship('Grade', backref='student', lazy=True)
    details = db.relationship('StudentDetail', backref='student', lazy=True)

class LessonRecord(db.Model):
    """Запись о проведенном уроке."""
    __tablename__ = 'lesson_records'
    
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    regular_lesson_id = db.Column(db.Integer, db.ForeignKey('regular_lessons.id'))
    workshop_id = db.Column(db.Integer, db.ForeignKey('workshops.id'))
    comment = db.Column(db.Text)
    grades = db.relationship('Grade', backref='lesson_record', lazy=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

class Grade(db.Model):
    """Оценка ученика за урок."""
    __tablename__ = 'grades'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    lesson_record_id = db.Column(db.Integer, db.ForeignKey('lesson_records.id'), nullable=False)
    academic_score = db.Column(db.Integer)
    classwork_score = db.Column(db.Integer)
    behavior_score = db.Column(db.Integer)
    comment = db.Column(db.Text)
    attendance = db.Column(db.String(20), default='present')
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)



class StudentDetail(db.Model):
    """Детальная характеристика ученика."""
    __tablename__ = 'student_details'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    date = db.Column(db.Date, nullable=False, default=date.today)
    behavior_score = db.Column(db.Integer)  
    behavior_tags = db.Column(db.String(500)) 
    discipline_score = db.Column(db.Integer)  
    discipline_notes = db.Column(db.String(20)) 
    knowledge_score = db.Column(db.Integer)  
    knowledge_interested = db.Column(db.Boolean, default=False)
    comprehension_score = db.Column(db.Integer)
    task_performance_score = db.Column(db.Integer)  
    task_performance_tags = db.Column(db.String(500))
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # student = db.relationship('Student', backref='details')
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

class Group(db.Model):
    """Модель группы учеников."""
    __tablename__ = 'groups'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)  # "Питон 5 класс"
    offline_school = db.Column(db.String(100), nullable=False)  # "Тет А Тет"
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Связи
    students = db.relationship('Student', backref='group', lazy=True)
    regular_lessons = db.relationship('RegularLesson', backref='group', lazy=True)



class SalaryCalculation(db.Model):
    """Расчет заработной платы."""
    __tablename__ = 'salary_calculations'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Период расчета
    period_start = db.Column(db.Date, nullable=False)
    period_end = db.Column(db.Date, nullable=False)
    
    # Тарифы
    indiv_rate = db.Column(db.Float, nullable=False, default=0.0)    # Индивидуальные занятия
    group_rate = db.Column(db.Float, nullable=False, default=0.0)    # Групповые занятия
    student_rate = db.Column(db.Float, nullable=False, default=0.0)  # За ученика
    
    # Расчетные данные
    total_indiv = db.Column(db.Float, default=0.0)
    total_groups = db.Column(db.Integer, default=0)
    total_students = db.Column(db.Integer, default=0)
    total_amount = db.Column(db.Float, default=0.0)
    
    # Дополнительная информация
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    