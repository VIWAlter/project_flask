from flask import Flask, render_template, request, redirect, url_for
from datetime import datetime, time, date, timedelta
from models import db, RegularLesson, Workshop, Student, LessonRecord, Grade, StudentDetail, Group, SalaryCalculation
import os
from sqlalchemy import or_
from auth import auth_bp, login_required, get_current_user

import math
from math import cos, sin, pi


app = Flask(__name__)
app.register_blueprint(auth_bp)
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'teaching.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'your-secret-key-here'  

db.init_app(app)

with app.app_context():
    db.create_all()

def get_schedule_for_date(target_date):
    """Возвращает расписание для указанной даты."""
    current_user = get_current_user()
    target_weekday = target_date.weekday()
    
    regular_today = RegularLesson.query.filter_by(
        weekday=target_weekday, 
        user_id=current_user.id
    ).all()
    
    workshops_today = Workshop.query.filter_by(
        date=target_date, 
        user_id=current_user.id
    ).all()
    
    today_schedule = regular_today + workshops_today
    return sorted(today_schedule, key=lambda event: event.start_time)
@app.context_processor
def utility_processor():
    return {
        'cos': math.cos,
        'sin': math.sin, 
        'pi': math.pi
    }
@app.route('/')
@app.route('/schedule/')
@app.route('/schedule/<string:date_str>')
@login_required
def index(date_str=None):
    current_user = get_current_user()
    if date_str:
        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            target_date = date.today()
    else:
        target_date = date.today()
    
    schedule = get_schedule_for_date(target_date)
    
    prev_day = target_date - timedelta(days=1)
    next_day = target_date + timedelta(days=1)
    
    is_today = target_date == date.today()
    
    return render_template(
        'index.html',
        target_date=target_date,
        schedule=schedule,
        prev_day=prev_day,
        next_day=next_day,
        is_today=is_today
    )

@app.route('/lessons')
@login_required
def lessons_list():
    current_user = get_current_user()
    
    groups = Group.query.filter_by(user_id=current_user.id)\
        .order_by(Group.name).all()
    
    workshops = Workshop.query.filter_by(user_id=current_user.id)\
        .order_by(Workshop.date).all()
    
    return render_template('lessons_list.html', 
                         groups=groups, 
                         workshops=workshops)

@app.route('/group/<int:group_id>')
@login_required
def group_detail(group_id):
    """Единственная страница группы - и уроки, и журнал, и всё остальное."""
    current_user = get_current_user()
    group = Group.query.filter_by(id=group_id, user_id=current_user.id).first_or_404()
    
    lessons = RegularLesson.query.filter_by(group_id=group_id, user_id=current_user.id)\
        .order_by(RegularLesson.weekday, RegularLesson.start_time).all()
    
    students = Student.query.filter_by(group_id=group_id, user_id=current_user.id).all()
    
    records = LessonRecord.query.filter(
        LessonRecord.regular_lesson_id.in_([lesson.id for lesson in lessons]),
        LessonRecord.user_id == current_user.id
    ).order_by(LessonRecord.date.desc()).all()
    
    return render_template('group_detail.html',
                         group=group,
                         lessons=lessons,
                         students=students,
                         records=records)

@app.route('/group/<int:group_id>/record', methods=['GET', 'POST'])
@login_required
def create_group_record(group_id):
    """Создание записи об уроке для группы."""
    current_user = get_current_user()
    group = Group.query.filter_by(id=group_id, user_id=current_user.id).first_or_404()
    lesson = RegularLesson.query.filter_by(id=group_id, user_id=current_user.id).first_or_404()
    students = Student.query.filter_by(group_id=lesson.group_id, user_id=current_user.id).all()
    
    if request.method == 'POST':
        
        record_date_str = request.form.get('date')
        record_date = datetime.strptime(record_date_str, '%Y-%m-%d').date()
        comment = request.form.get('comment', '')
        
        first_lesson = group.regular_lessons[0]
        
        lesson_record = LessonRecord(
            date=record_date,
            regular_lesson_id=first_lesson.id, 
            comment=comment,
            user_id=current_user.id
        )
        db.session.add(lesson_record)
        db.session.flush()
        
        for student in students:
            attendance = request.form.get(f'attendance_{student.id}', 'present')
            academic_score = request.form.get(f'academic_{student.id}')
            classwork_score = request.form.get(f'classwork_{student.id}')
            behavior_score = request.form.get(f'behavior_{student.id}')
            student_comment = request.form.get(f'comment_{student.id}', '')
            
            grade = Grade(
                student_id=student.id,
                lesson_record_id=lesson_record.id,
                attendance=attendance,
                academic_score=int(academic_score) if academic_score and attendance == 'present' else None,
                classwork_score=int(classwork_score) if classwork_score and attendance == 'present' else None,
                behavior_score=int(behavior_score) if behavior_score and attendance == 'present' else None,
                comment=student_comment,
                user_id=current_user.id
            )
            db.session.add(grade)
        
        db.session.commit()
        return redirect(url_for('group_detail', group_id=group_id))
    
    return render_template('create_record.html', 
                         group=group,
                         students=students,
                         today=date.today())

@app.route('/group/<int:group_id>/add_student', methods=['POST'])
@login_required
def add_student_to_group(group_id):
    """Добавление ученика в группу."""
    current_user = get_current_user()
    group = Group.query.filter_by(id=group_id, user_id=current_user.id).first_or_404()
    
    student_name = request.form.get('student_name')
    if student_name:
        student = Student(
            name=student_name, 
            group_id=group_id,
            user_id=current_user.id
        )
        db.session.add(student)
        db.session.commit()
    
    return redirect(url_for('group_detail', group_id=group_id))

import shutil
from datetime import datetime

@app.route('/students')
@login_required
def students_list():
    """Страница со списком всех учеников."""
    current_user = get_current_user()
    search_query = request.args.get('search', '').strip()
    
    
    query = Student.query.filter_by(user_id=current_user.id)
    
    if search_query:
        query = query.filter(Student.name.ilike(f'%{search_query}%'))
    
    students = query.order_by(Student.name).all()
    
    return render_template('students_list.html', 
                         students=students, 
                         search_query=search_query)

@app.route('/student/<int:student_id>')
@login_required
def student_detail(student_id):
    """Детальная страница ученика."""
    current_user = get_current_user()
    
    
    student = Student.query.filter_by(id=student_id, user_id=current_user.id).first_or_404()
    details = StudentDetail.query.filter_by(student_id=student_id, user_id=current_user.id)\
        .order_by(StudentDetail.date.desc()).all()
    
    return render_template('student_detail.html', 
                         student=student, 
                         details=details)


@app.route('/student/<int:student_id>/add_detail', methods=['GET', 'POST'])
@login_required
def add_student_detail(student_id):
    """Добавление детальной характеристики ученику."""
    current_user = get_current_user()
    
    
    student = Student.query.filter_by(id=student_id, user_id=current_user.id).first_or_404()
    
    behavior_tags_list1 = {
        "Гиперактивный" : "истощает внимание класса, с трудом сидит на месте", 
        "Активный / Подвижный" : "живой, вовлеченный, легко отвлекается и может нарушать дисциплину",
        "Импульсивный" : "склонен действовать по первому побуждению, не обдумывая последствий", 
        "Уравновешенный" : "Сохраняет спокойствие, стабилен в проявлениях настроения", 
        "Спокойный" : "не создаёт проблем на уроке, но может быть пассивным и 'фоновым'", 
        "Медлительный" : "тормозит общий темп работы, не успевает за уроком, 'копается'",
        "Тугодум" : "Тормозит в работе, требует индивидуального темпа"
    }
    
    behavior_tags_list2 = {
        "Лидер": "Первым проявляет инициативу, но может подавлять других, стремится доминировать",
        "Конфликтный": "часто вступает в споры, отстаивает свою точку зрения агрессивно",
        "Общительный": "легко идёт на контакт, может быть болтливым на уроках",
        "Дипломатичный": "Тактичен, находит компромиссы, иногда чрезмерно гибок",
        "Эмпатичный": "Помогает остальным, и может отвлекаться от учёбы",
        "Наблюдатель": "предпочитает сначала изучать со стороны, не включается в практ. работу",
        "Ведомый": "Не имеет собственного мнения, стремится к общей цели, легко соглашается с большинством",
        "Стеснительный": "ведёт себя сдержанно, сложнее вызвать на дискуссию",
        "Замкнутый": "плохо идёт на контакт, не учитывает правки, вероятно проблемы с социализацией",
        "Несубординированный": "может лезть не в своё дело, нарушать субординацию"
    }

    behavior_tags_list3 = {
        "Техник": "мыслит чёткими причинно-следственными связями, сложности в эмоциональном всприятии",
        "Гуманитарий": "легко воспринимает предметы, связанные с языком, искусством, эмоциями",
        "Практик": "'зачем мне это знать?', ориентирован на результат",
        "Критически мыслящий": "подвергает сомнению слова учителя, может спорить по мелочам",
        "Быстро схватывает": "быстро понимает новый материал, может заскучать",
        "Креативная продуктивность": "мыслит нестандартно, генерирует оригинальные идеи",
        "Креативная непродуктивость": "предлагает нереализуемые идеи, игнорирует инструкции и алгоритмы",
        "Рассеянный": "внимание легко переключается, может забывать инструкции, 'не собран'",
        "Негибкий": "боится отступить от правил, негибкий"
    }

    behavior_tags_list4 = {
        "Эмоциональный": "неустойчив, его реакции сложно предсказать, может быть истеричным",
        "Уверенный в себе": "верит в свои силы, не боится вызовов и публичных выступлений",
        "ЧСВ": "может быть самоуверенным, не воспринимает критику, не работает над ошибками",
        "Тревожный": "склонен переживать из-за оценок, часто ожидает негативного исхода",
        "Впечатлительный": "глубоко эмоционально реагирует на события",
        "Оптимистичный / Позитивный": "видит хорошее в ситуациях, обладает бодрым настроем",
        "Чувствительный": "на замечания может реагировать слезами или обидой",
        "Уравновешенный эмоционально": "эмоции стабильны, его сложно 'расшатать'",
        "Пассивный эмоционально": "часто безразличен, его сложно 'зажечь'",
        "Самокритичный": "склонен анализировать свои ошибки и бывает недоволен своими результатами",
        "Неуверенный": "неадекватно заниженная самооценка, отказывается от сложных задач заранее",
        "Упрямый": "может быть упрямым, неспособным признать свою неправоту",
        "Быстро сдается": "теряет мотивацию и интерес при первой же неудаче"
    }
    behavior_tags_list5 = {
        "Исполнительный": "добросовестно выполняет поручения, ответственно относится к задачам",
        "Инициативный": "сам предлагает идеи, берётся за дополнительные задачи без напоминаний",
        "Безинициативный": "хорошо выполняет только чёткие инструкции, не способен на инициативу",
        "Целеустремлённый": "видит цель обучения, прикладывает усилия для её достижения",
        "Зацикленный": "может быть 'зациклен' только на своих интересах, игнорируя остальное",
        "Ответственный": "осознаёт важность своих действий и выполняет задания",
        "Ленивый": "ждёт внешних указаний, не проявляет собственной активности в обучении",
        "Старательный": "прилагает максимум усилий, даже если результат не всегда идеален",
        "Зубрила": "часто 'зубрит', не вникая в суть, низкая эффективность труда",
        "Настойчивый": "не сдаётся перед трудностями, продолжает пытаться",
        "Дисциплинированный": "способен заставить себя делать то, что нужно, даже через 'не хочу'"
    }


    
    task_performance_tags_list = {
        "Соответствует стандартам": "работа отвечает всем критериям оценки",
        "Превышает стандарты": "работа демонстрирует уровень выше требуемого",
        "Не соответствует стандартам": "работа не отвечает базовым критериям",
        "Оригинальные": "работа содержит уникальные элементы/решения",
        "Типовые": "работа выполнена по стандартному шаблону",
        "Сложные": "работа содержит элементы повышенной сложности", 
        "Простые": "работа выполнена на базовом уровне",
        "Объёмные": "работа содержит большой объём проработанного материала",
        "Компактные": "работа содержит только основной материал",
        "Сбалансированные": "все элементы работы гармонично сочетаются",
        "Дисбаланс сложности": "одни элементы перегружены, другие упрощены"
    }
    
    if request.method == 'POST':
        behavior_score = request.form.get('behavior_score')
        selected_key1 = request.form.get('selected_key1')  # ключ из первой сферы
        selected_key2 = request.form.get('selected_key2')  # ключ из второй сферы  
        selected_key3 = request.form.get('selected_key3')  # ключ из третьей сферы
        selected_key4 = request.form.get('selected_key4')  # ключ из четвертой сферы
        selected_key5 = request.form.get('selected_key5')  # ключ из пятой сферы

        # Собираем ЗНАЧЕНИЯ (описания) по выбранным ключам
        selected_tags = []
        if selected_key1:
            selected_tags.append(behavior_tags_list1[selected_key1])
        if selected_key2:
            selected_tags.append(behavior_tags_list2[selected_key2])
        if selected_key3:
            selected_tags.append(behavior_tags_list3[selected_key3])
        if selected_key3:
            selected_tags.append(behavior_tags_list4[selected_key4])
        if selected_key5:
            selected_tags.append(behavior_tags_list5[selected_key5])
        discipline_score = request.form.get('discipline_score')
        discipline_notes = request.form.get('discipline_notes')
        
        knowledge_score = request.form.get('knowledge_score')
        knowledge_interested = 'knowledge_interested' in request.form
        
        comprehension_score = request.form.get('comprehension_score')
        
        task_performance_score = request.form.get('task_performance_score')
        task_performance_tags = request.form.getlist('task_performance_tags')
        
        comment = request.form.get('comment', '')
        
        student_detail = StudentDetail(
            student_id=student_id,
            behavior_score=int(behavior_score) if behavior_score else None,
            behavior_tags=','.join(selected_tags),
            discipline_score=int(discipline_score) if discipline_score else None,
            discipline_notes=discipline_notes,
            knowledge_score=int(knowledge_score) if knowledge_score else None,
            knowledge_interested=knowledge_interested,
            comprehension_score=int(comprehension_score) if comprehension_score else None,
            task_performance_score=int(task_performance_score) if task_performance_score else None,
            task_performance_tags=','.join(task_performance_tags),
            comment=comment,
            user_id=current_user.id  
        )
        
        db.session.add(student_detail)
        db.session.commit()
        
        return redirect(url_for('student_detail', student_id=student_id))
    
    return render_template('add_student_detail.html',
                         student=student,
                         behavior_tags_list1=behavior_tags_list1,
                         behavior_tags_list2=behavior_tags_list2,
                         behavior_tags_list3=behavior_tags_list3,
                         behavior_tags_list4=behavior_tags_list4,
                         behavior_tags_list5=behavior_tags_list5,
                         task_performance_tags_list=task_performance_tags_list)

@app.route('/rating')
@login_required
def students_rating():
    """Рейтинговая таблица всех учеников."""
    current_user = get_current_user()
    class_filter = request.args.get('class', 'all')
    
    # Получаем ВСЕ группы пользователя (даже без оценок)
    all_groups = Group.query.filter_by(user_id=current_user.id).order_by(Group.name).all()
    
    # Получаем учеников текущего пользователя
    students = Student.query.filter_by(user_id=current_user.id).order_by(Student.name).all()
    
    rating_data = []
    
    for student in students:
        # Фильтруем характеристики текущего пользователя
        details = StudentDetail.query.filter_by(student_id=student.id, user_id=current_user.id).all()
        
        if details:
            behavior_scores = [d.behavior_score for d in details if d.behavior_score is not None]
            discipline_scores = [d.discipline_score for d in details if d.discipline_score is not None]
            knowledge_scores = [d.knowledge_score for d in details if d.knowledge_score is not None]
            comprehension_scores = [d.comprehension_score for d in details if d.comprehension_score is not None]
            task_performance_scores = [d.task_performance_score for d in details if d.task_performance_score is not None]
            
            behavior_avg = sum(behavior_scores) / len(behavior_scores) if behavior_scores else 0
            discipline_avg = sum(discipline_scores) / len(discipline_scores) if discipline_scores else 0
            knowledge_avg = sum(knowledge_scores) / len(knowledge_scores) if knowledge_scores else 0
            comprehension_avg = sum(comprehension_scores) / len(comprehension_scores) if comprehension_scores else 0
            task_performance_avg = sum(task_performance_scores) / len(task_performance_scores) if task_performance_scores else 0
            
            total_score = behavior_avg + discipline_avg + knowledge_avg + comprehension_avg + task_performance_avg
            
            rating_data.append({
                'student': student,
                'behavior_avg': round(behavior_avg, 1),
                'discipline_avg': round(discipline_avg, 1),
                'knowledge_avg': round(knowledge_avg, 1),
                'comprehension_avg': round(comprehension_avg, 1),
                'task_performance_avg': round(task_performance_avg, 1),
                'total_score': round(total_score, 1),
                'assessments_count': len(details)
            })
    
    rating_data.sort(key=lambda x: x['total_score'], reverse=True)
    
    # Получаем список классов из групп (всегда полный список)
    classes = [group.name for group in all_groups]
    classes.sort()
    
    # Применяем фильтр по классу
    if class_filter != 'all':
        rating_data = [data for data in rating_data 
                   if data['student'].group and data['student'].group.id == int(class_filter)]
        
    class_avg = {
            'behavior': 0,
            'discipline': 0,
            'knowledge': 0,
            'comprehension': 0,
            'performance': 0
        }
        
    if rating_data:
        class_avg = {
                'behavior': sum(data['behavior_avg'] for data in rating_data) / len(rating_data),
                'discipline': sum(data['discipline_avg'] for data in rating_data) / len(rating_data),
                'knowledge': sum(data['knowledge_avg'] for data in rating_data) / len(rating_data),
                'comprehension': sum(data['comprehension_avg'] for data in rating_data) / len(rating_data),
                'performance': sum(data['task_performance_avg'] for data in rating_data) / len(rating_data)
            }


    return render_template('students_rating.html',
                         rating_data=rating_data,
                         all_groups=all_groups,  
                         classes=classes,
                         current_class=class_filter,
                         class_avg=class_avg)

@app.route('/admin/lessons')
@login_required
def admin_lessons():
    """Админка для управления уроками."""
    current_user = get_current_user()
    
    # Получаем группы вместо отдельных уроков
    groups = Group.query.filter_by(user_id=current_user.id)\
        .order_by(Group.name).all()
    
    workshops = Workshop.query.filter_by(user_id=current_user.id)\
        .order_by(Workshop.date).all()
    
    return render_template('admin_lessons.html', 
                         groups=groups, 
                         workshops=workshops)

@app.route('/admin/lessons/add_regular', methods=['GET', 'POST'])
@login_required
def add_regular_lesson():
    """Добавление регулярного урока."""
    from flask import flash 
    current_user = get_current_user()
    
    if request.method == 'POST':
        title = request.form.get('title')
        offline_school = request.form.get('offline_school')
        
        weekdays = request.form.getlist('weekdays')
        
        if not weekdays:
            error_message = "Выберите хотя бы один день для занятий"
            return render_template('add_regular_lesson.html', error=error_message)
        
        group = Group(
            name=title,
            offline_school=offline_school,
            user_id=current_user.id
        )
        db.session.add(group)
        db.session.flush()
        
        lessons_created = 0
        error_messages = []
        
        for weekday_str in weekdays:
            weekday = int(weekday_str)
            
            start_time_str = request.form.get(f'start_time_{weekday_str}')
            end_time_str = request.form.get(f'end_time_{weekday_str}')
            
            if not start_time_str or not end_time_str:
                error_messages.append(f'Для {get_weekday_name(weekday)} не указано время')
                continue
            
            try:
                start_time = datetime.strptime(start_time_str, '%H:%M').time()
                end_time = datetime.strptime(end_time_str, '%H:%M').time()
                
                lesson = RegularLesson(
                    title=title,
                    offline_school=offline_school,
                    weekday=weekday,
                    start_time=start_time,
                    end_time=end_time,
                    user_id=current_user.id,
                    group_id=group.id
                )
                db.session.add(lesson)
                lessons_created += 1
                
            except ValueError as e:
                error_messages.append(f'Ошибка в формате времени для {get_weekday_name(weekday)}')
                continue
        
        if lessons_created == 0:
            db.session.rollback()
            error_message = "Не удалось создать ни одного урока. Проверьте введенные данные."
            if error_messages:
                error_message += " " + "; ".join(error_messages)
            return render_template('add_regular_lesson.html', error=error_message)
        
        db.session.commit()
        success_message = f'Группа создана! Добавлено {lessons_created} урок(а/ов) в расписание.'
        if error_messages:
            success_message += " Проблемы: " + "; ".join(error_messages)
        
        return redirect(url_for('admin_lessons', success=success_message))
    
    return render_template('add_regular_lesson.html')

def get_weekday_name(weekday):
    days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    return days[weekday] if 0 <= weekday < 7 else "Неизвестно"

@app.route('/admin/lessons/edit_regular/<int:lesson_id>', methods=['GET', 'POST'])
@login_required
def edit_regular_lesson(lesson_id):
    """Редактирование группы и её расписания."""
    current_user = get_current_user()
    
    lesson = RegularLesson.query.filter_by(id=lesson_id, user_id=current_user.id).first_or_404()
    group = lesson.group
    
    if request.method == 'POST':
        group.name = request.form.get('title')
        group.offline_school = request.form.get('offline_school')
        
        weekdays = request.form.getlist('weekdays')
        
        if not weekdays:
            error_message = "Выберите хотя бы один день для занятий"
            return render_template('edit_regular_lesson.html', group=group, error=error_message)
        
        RegularLesson.query.filter_by(group_id=group.id).delete()
        
        lessons_created = 0
        error_messages = []
        
        for weekday_str in weekdays:
            weekday = int(weekday_str)
            start_time_str = request.form.get(f'start_time_{weekday_str}')
            end_time_str = request.form.get(f'end_time_{weekday_str}')
            
            if not start_time_str or not end_time_str:
                error_messages.append(f'Для {get_weekday_name(weekday)} не указано время')
                continue
            
            try:
                start_time = datetime.strptime(start_time_str, '%H:%M').time()
                end_time = datetime.strptime(end_time_str, '%H:%M').time()
                
                new_lesson = RegularLesson(
                    title=group.name,
                    offline_school=group.offline_school,
                    weekday=weekday,
                    start_time=start_time,
                    end_time=end_time,
                    user_id=current_user.id,
                    group_id=group.id
                )
                db.session.add(new_lesson)
                lessons_created += 1
                
            except ValueError:
                error_messages.append(f'Ошибка в формате времени для {get_weekday_name(weekday)}')
                continue
        
        if lessons_created == 0:
            db.session.rollback()
            error_message = "Не удалось сохранить изменения. Проверьте введенные данные."
            if error_messages:
                error_message += " " + "; ".join(error_messages)
            return render_template('edit_regular_lesson.html', group=group, error=error_message)
        
        db.session.commit()
        success_message = f'Группа обновлена! Обновлено {lessons_created} урок(а/ов) в расписании.'
        return redirect(url_for('admin_lessons', success=success_message))
    
    return render_template('edit_regular_lesson.html', group=group)

@app.route('/admin/groups/delete/<int:group_id>', methods=['POST'])
@login_required
def delete_group(group_id):
    """Удаление группы со ВСЕМИ данными: учениками, оценками, характеристиками и уроками."""
    current_user = get_current_user()
    group = Group.query.filter_by(id=group_id, user_id=current_user.id).first_or_404()
    
    lesson_ids = [lesson.id for lesson in group.regular_lessons]
    
    student_ids = [student.id for student in group.students]
    if student_ids:
        Grade.query.filter(Grade.student_id.in_(student_ids)).delete()
    
    if student_ids:
        StudentDetail.query.filter(StudentDetail.student_id.in_(student_ids)).delete()
    
    if lesson_ids:
        lesson_records = LessonRecord.query.filter(
            LessonRecord.regular_lesson_id.in_(lesson_ids)
        ).all()
        lesson_record_ids = [record.id for record in lesson_records]
        
        if lesson_record_ids:
            Grade.query.filter(Grade.lesson_record_id.in_(lesson_record_ids)).delete()
            LessonRecord.query.filter(LessonRecord.id.in_(lesson_record_ids)).delete()
    
    Student.query.filter_by(group_id=group_id).delete()
    
    RegularLesson.query.filter_by(group_id=group_id).delete()
    
    db.session.delete(group)
    
    db.session.commit()
    
    return redirect(url_for('admin_lessons'))
@app.route('/admin/lessons/add_workshop', methods=['GET', 'POST'])
@login_required
def add_workshop():
    """Добавление мастер-класса."""
    current_user = get_current_user()
    
    if request.method == 'POST':
        title = request.form.get('title')
        offline_school = request.form.get('offline_school')
        date_str = request.form.get('date')
        start_time_str = request.form.get('start_time')
        end_time_str = request.form.get('end_time')
        
        workshop_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        start_time = datetime.strptime(start_time_str, '%H:%M').time()
        end_time = datetime.strptime(end_time_str, '%H:%M').time()
        
        workshop = Workshop(
            title=title,
            offline_school=offline_school,
            date=workshop_date,
            start_time=start_time,
            end_time=end_time,
            user_id=current_user.id  
        )
        
        db.session.add(workshop)
        db.session.commit()
        
        return redirect(url_for('admin_lessons'))
    
    return render_template('add_workshop.html', today=date.today())

@app.route('/admin/workshops/delete/<int:workshop_id>', methods=['POST'])
@login_required
def delete_workshop(workshop_id):
    """Удаление мастер-класса."""
    current_user = get_current_user()
    workshop = Workshop.query.filter_by(id=workshop_id, user_id=current_user.id).first_or_404()
    
    if workshop.students:
        return "Нельзя удалить мастер-класс с учениками. Сначала удалите учеников.", 400
    
    db.session.delete(workshop)
    db.session.commit()
    
    return redirect(url_for('admin_lessons'))


@app.route('/student/<int:student_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_student(student_id):
    """Редактирование ученика."""
    current_user = get_current_user()
    student = Student.query.filter_by(id=student_id, user_id=current_user.id).first_or_404()
    
    groups = Group.query.filter_by(user_id=current_user.id)\
        .order_by(Group.name).all()
    
    if request.method == 'POST':
        new_group_id = request.form.get('new_group_id') 
        student.name = request.form.get('name')
        
        if new_group_id:
            new_group = Group.query.filter_by(
                id=int(new_group_id), 
                user_id=current_user.id
            ).first()
            
            if new_group:
                student.group_id = int(new_group_id) 
                if new_group.regular_lessons:
                    student.regular_lesson_id = new_group.regular_lessons[0].id
        
        db.session.commit()
        
        referrer = request.referrer
        group_id = student.group_id
        
        if referrer and '/group/' in referrer:
            return redirect(referrer)
        elif group_id:
            return redirect(url_for('group_detail', group_id=group_id))
        else:
            return redirect(url_for('students_list'))
    
    return render_template('edit_student.html', 
                         student=student, 
                         groups=groups, 
                         current_group_id=student.group_id) 
@app.route('/student/<int:student_id>/delete', methods=['POST'])
@login_required
def delete_student(student_id):
    """Удаление ученика."""
    current_user = get_current_user()
    student = Student.query.filter_by(id=student_id, user_id=current_user.id).first_or_404()
    lesson_id = student.regular_lesson_id
    
    
    Grade.query.filter_by(student_id=student_id, user_id=current_user.id).delete()
    StudentDetail.query.filter_by(student_id=student_id, user_id=current_user.id).delete()
    
    db.session.delete(student)
    db.session.commit()
    referrer = request.referrer
    group_id = student.group_id

    if referrer and '/group/' in referrer:
        return redirect(referrer)
    elif group_id:
        return redirect(url_for('group_detail', group_id=group_id))
    else:
        # Иначе - на список учеников
        return redirect(url_for('students_list'))


@app.route('/salary', methods=['GET', 'POST'])
@login_required
def salary_calculator():
    """Интерактивный калькулятор зарплаты с календарем."""
    current_user = get_current_user()
    
    # Период по умолчанию - текущий месяц
    today = date.today()
    period_start = request.args.get('period_start', today.replace(day=1).strftime('%Y-%m-%d'))
    period_end = request.args.get('period_end', (today.replace(day=28) + timedelta(days=4)).strftime('%Y-%m-%d'))
    
    # Преобразуем даты
    start_date = datetime.strptime(period_start, '%Y-%m-%d').date()
    end_date = datetime.strptime(period_end, '%Y-%m-%d').date()
    
    # Получаем все уроки пользователя за период
    regular_lessons = get_lessons_in_period(current_user.id, start_date, end_date)
    
    # Получаем мастер-классы за период
    workshops = Workshop.query.filter(
        Workshop.user_id == current_user.id,
        Workshop.date >= start_date,
        Workshop.date <= end_date
    ).all()
    
    # Тарифы из формы или по умолчанию
    indiv_rate = float(request.form.get('indiv_rate', request.args.get('indiv_rate', 0)))
    group_rate = float(request.form.get('group_rate', request.args.get('group_rate', 0)))
    student_rate = float(request.form.get('student_rate', request.args.get('student_rate', 0)))
    
    if request.method == 'POST':
        # Обрабатываем галочки "Не проведено"
        conducted_lessons = request.form.getlist('conducted_lessons')
        conducted_workshops = request.form.getlist('conducted_workshops')
        
        # Рассчитываем зарплату
        calculation = calculate_salary_interactive(
            regular_lessons, workshops, conducted_lessons, conducted_workshops,
            indiv_rate, group_rate, student_rate
        )
        
        # Сохраняем расчет если нужно
        if request.form.get('save_calculation'):
            salary_calc = SalaryCalculation(
                user_id=current_user.id,
                period_start=start_date,
                period_end=end_date,
                indiv_rate=indiv_rate,
                group_rate=group_rate,
                student_rate=student_rate,
                total_indiv=calculation['total_indiv'],
                total_groups=calculation['total_groups'],
                total_students=calculation['total_students'],
                total_amount=calculation['total_amount'],
                comment=request.form.get('comment', '')
            )
            db.session.add(salary_calc)
            db.session.commit()
        
        return render_template('salary_calculator.html',
                             calculation=calculation,
                             regular_lessons=regular_lessons,
                             workshops=workshops,
                             period_start=period_start,
                             period_end=period_end,
                             indiv_rate=indiv_rate,
                             group_rate=group_rate,
                             student_rate=student_rate,
                             conducted_lessons=conducted_lessons,
                             conducted_workshops=conducted_workshops)
    
    return render_template('salary_calculator.html',
                         regular_lessons=regular_lessons,
                         workshops=workshops,
                         period_start=period_start,
                         period_end=period_end,
                         indiv_rate=indiv_rate,
                         group_rate=group_rate,
                         student_rate=student_rate)

def get_lessons_in_period(user_id, start_date, end_date):
    """Получает все уроки за период с датами проведения."""
    # Создаем список всех возможных дат для регулярных уроков
    lessons_with_dates = []
    
    # Получаем все регулярные уроки пользователя
    regular_lessons = RegularLesson.query.filter_by(user_id=user_id).all()
    
    for lesson in regular_lessons:
        current_date = start_date
        while current_date <= end_date:
            # Проверяем, попадает ли день недели урока в период
            if current_date.weekday() == lesson.weekday:
                # Проверяем, была ли запись об этом уроке
                lesson_record = LessonRecord.query.filter_by(
                    regular_lesson_id=lesson.id,
                    date=current_date
                ).first()
                
                lessons_with_dates.append({
                    'lesson': lesson,
                    'date': current_date,
                    'has_record': lesson_record is not None,
                    'record': lesson_record
                })
            
            current_date += timedelta(days=1)
    
    return lessons_with_dates

def calculate_salary_interactive(regular_lessons, workshops, conducted_lessons, conducted_workshops,
                               indiv_rate, group_rate, student_rate):
    """Рассчитывает зарплату на основе проведенных занятий."""
    total_indiv = 0
    total_groups = 0
    total_students = 0
    
    # Обрабатываем регулярные уроки
    conducted_lessons_set = set(conducted_lessons)
    for lesson_data in regular_lessons:
        lesson_key = f"{lesson_data['lesson'].id}_{lesson_data['date'].strftime('%Y-%m-%d')}"
        
        # Если урок отмечен как проведенный или есть запись о проведении
        if lesson_key in conducted_lessons_set or lesson_data['has_record']:
            lesson = lesson_data['lesson']
            
            # Определяем тип занятия (индивидуальное/групповое)
            student_count = len(lesson.group.students) if lesson.group else 0
            
            if student_count <= 1:
                # Индивидуальное занятие
                duration = calculate_lesson_duration(lesson.start_time, lesson.end_time)
                total_indiv += duration * indiv_rate
            else:
                # Групповое занятие
                total_groups += 1
            
            # Учитываем учеников
            total_students += student_count
    
    # Обрабатываем мастер-классы
    conducted_workshops_set = set(conducted_workshops)
    for workshop in workshops:
        workshop_key = f"workshop_{workshop.id}"
        
        if workshop_key in conducted_workshops_set:
            student_count = len(workshop.students)
            
            if student_count <= 1:
                duration = calculate_lesson_duration(workshop.start_time, workshop.end_time)
                total_indiv += duration * indiv_rate
            else:
                total_groups += 1
            
            total_students += student_count
    
    # Рассчитываем общую сумму
    total_amount = (total_indiv + 
                   total_groups * group_rate + 
                   total_students * student_rate)
    
    return {
        'total_indiv': round(total_indiv, 2),
        'total_groups': total_groups,
        'total_students': total_students,
        'total_amount': round(total_amount, 2),
        'indiv_amount': round(total_indiv, 2),
        'group_amount': round(total_groups * group_rate, 2),
        'student_amount': round(total_students * student_rate, 2)
    }

def calculate_lesson_duration(start_time, end_time):
    """Вычисляет продолжительность урока в часах."""
    duration = (datetime.combine(date.today(), end_time) - 
               datetime.combine(date.today(), start_time))
    return duration.total_seconds() / 3600

if __name__ == '__main__':
    app.run(debug=True)