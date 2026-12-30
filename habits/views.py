from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import UserCreationForm
from .models import Habit, UserHabit, HabitTracking
from datetime import date, timedelta
from django.db.models import F, Q
from django.contrib import messages
from django.views.decorators.cache import never_cache
import random

#condicio per considerar un habit completat
def completed_habit_filter():

    return (
        Q(
            user_habit__habit__habit_type="maximum",
            progress__gte=0,
            progress__lte=F("user_habit__goal")
        )
        |
        (
            ~Q(user_habit__habit__habit_type="maximum")
            & Q(progress__gte=F("user_habit__goal"))
        )
    )

#comprovar si un registre esta completat
def is_habit_completed(tracking):

    if tracking.user_habit.habit.habit_type == "maximum":
        return 0 <= tracking.progress <= tracking.user_habit.goal

    return tracking.progress >= tracking.user_habit.goal

def register_view(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = UserCreationForm()

    return render(request, 'habits/register.html', {'form': form})

def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('dashboard')
    else:
        form = AuthenticationForm()

    return render(request, 'habits/login.html', {'form': form})


def home(request):
    return render(request, 'habits/home.html')

def contacte(request):
    return render(request, 'habits/contacte.html')

@login_required
def delete_habit(request, habit_id):

    habit = get_object_or_404(
        Habit,
        id=habit_id,
        user=request.user
    )

    if request.method == "POST":
        habit.delete()
        messages.success(request, "Hàbit eliminat correctament")

    return redirect("edit_habits")

#evita tornar enrere despres de tancar sessio

@login_required
def edit_habit(request, tracking_id):

    tracking = get_object_or_404(
        HabitTracking,
        id=tracking_id,
        user_habit__user=request.user,
        user_habit__habit__user=request.user
    )

    habit = tracking.user_habit.habit

    icons = [
        "amor", "estrella", "libro", "loto",
        "zapato", "sobre", "usuario", "usuarios",
        "carrito", "gorro", "hogar", "megafono"
    ]

    colors = [
        "negro", "azul", "verde",
        "naranja", "rojo", "lila"
    ]

    #icona i color actuals de l'habit
    current_icon = "amor"
    current_color = "negro"

    if habit.icon:
        filename = habit.icon.split("/")[-1].replace(".png", "")
        parts = filename.rsplit("_", 1)

        if len(parts) == 2:
            current_icon, current_color = parts

    if request.method == "POST":

        name = request.POST.get("habit_name", "").strip()
        icon = request.POST.get("habit_icon")
        color = request.POST.get("habit_color")

        habit_exists = Habit.objects.filter(
            Q(user__isnull=True) | Q(user=request.user),
            name__iexact=name
        ).exclude(id=habit.id).exists()

        if not name or len(name) > 100:
            messages.error(request, "Nom de l'hàbit incorrecte")
        elif habit_exists:
            messages.error(request, "Ja existeix un hàbit amb aquest nom")
        elif icon not in icons or color not in colors:
            messages.error(request, "Icona o color incorrectes")
        else:
            habit.name = name
            habit.icon = f"habits/icons/custom/{icon}_{color}.png"
            habit.save()

            return redirect("habit_detail", tracking_id=tracking.id)

    return render(request, "habits/edit_habit.html", {
        "habit": habit,
        "tracking": tracking,
        "icons": icons,
        "colors": colors,
        "current_icon": current_icon,
        "current_color": current_color,
    })


@never_cache
@login_required
def dashboard(request):

    user = request.user
    today = date.today()

    #dia actual de la setmana
    #0 dilluns, 6 diumenge
    today_weekday = str(today.weekday())

    #habits actius de l'usuari
    user_habits = UserHabit.objects.filter(
        user=user
    ).select_related("habit")

    #habits programats per avui
    today_user_habits = []

    for uh in user_habits:

        habit_days = uh.days.split(",")

        if today_weekday in habit_days:
            today_user_habits.append(uh)

    #crear registres d'avui
    for uh in today_user_habits:

        if uh.habit.habit_type in ["boolean", "maximum"]:

            HabitTracking.objects.get_or_create(
                user_habit=uh,
                date=today,
                defaults={"progress": -1}
            )

        else:

            HabitTracking.objects.get_or_create(
                user_habit=uh,
                date=today
            )

    #registres dels habits d'avui
    habit_trackings = HabitTracking.objects.filter(
        user_habit__in=today_user_habits,
        date=today
    ).select_related(
        "user_habit",
        "user_habit__habit"
    )

    #calcular percentatge
    for t in habit_trackings:

        goal = t.user_habit.goal if t.user_habit.goal > 0 else 1

        percentage = int((t.progress / goal) * 100)

        if percentage > 100:
            percentage = 100

        t.percentage = percentage


        #missatges pels habits de quantitat
        if t.user_habit.habit.habit_type not in ["boolean", "maximum"]:

            if percentage == 0:

                messages_list = [
                    "Encara ets a temps de començar!",
                    "Comença avui, cada pas compta!"
                ]

            elif percentage < 25:

                messages_list = [
                    "Bon començament, continua així!",
                    "Ja has fet el primer pas!"
                ]

            elif percentage < 50:

                messages_list = [
                    "Vas per bon camí!",
                    "Continua així, cada vegada queda menys!"
                ]

            elif percentage < 75:

                messages_list = [
                    "Ja has superat la meitat!",
                    "Molt bé, segueix mantenint el ritme!"
                ]

            elif percentage < 100:

                messages_list = [
                    "Et queda molt poc!",
                    "Gairebé ho tens, una mica més!"
                ]

            else:

                messages_list = [
                    "Objectiu completat avui!",
                    "Molt bé, objectiu aconseguit!"
                ]

            t.motivational_message = random.choice(messages_list)

    #habits completats avui
    completed = habit_trackings.filter(
        completed_habit_filter()
    ).count()

    return render(request, "habits/dashboard.html", {
        "habit_trackings": habit_trackings,
        "completed": completed,
    })


@never_cache
@login_required
def estadistiques(request):

    user = request.user
    today = date.today()

    #habits de l'usuari
    user_habits = UserHabit.objects.filter(
        user=user
    ).select_related("habit")

    #dia actual de la setmana
    today_weekday = str(today.weekday())

    #habits programats per avui
    today_user_habits = []

    for uh in user_habits:

        habit_days = uh.days.split(",")

        if today_weekday in habit_days:
            today_user_habits.append(uh)


    #registres d'avui
    habit_trackings = HabitTracking.objects.filter(
        user_habit__in=today_user_habits,
        date=today
    ).select_related(
        "user_habit",
        "user_habit__habit"
    )


    #habits completats avui
    completed = habit_trackings.filter(
        progress__gte=F("user_habit__goal")
    ).count()


    #total d'habits d'avui
    total = habit_trackings.count()


    #percentatge completat avui
    if total > 0:

        percentage = int(
            (completed / total) * 100
        )

    else:

        percentage = 0


    #ultims 7 dies

    last_trackings = HabitTracking.objects.filter(
        user_habit__user=user,
        date__range=[
            today - timedelta(days=6),
            today
        ]
    ).select_related(
        "user_habit",
        "user_habit__habit"
    )


    history = []


    for i in range(6, -1, -1):

        day = today - timedelta(days=i)

        day_weekday = str(
            day.weekday()
        )


        #habits programats aquell dia
        scheduled_habits = [
            uh
            for uh in user_habits
            if day_weekday in uh.days.split(",")
        ]


        #registres d'aquell dia
        day_trackings = [
            tracking
            for tracking in last_trackings
            if tracking.date == day
            and tracking.user_habit in scheduled_habits
        ]


        if day_trackings:

            total_day = len(
                day_trackings
            )

            completed_day = sum(
                1
                for tracking in day_trackings
                if is_habit_completed(tracking)
            )

            percentage_day = int(
                (completed_day / total_day) * 100
            )


            history.append({
                "date": day,
                "has_data": True,
                "completed": completed_day,
                "total": total_day,
                "percentage": percentage_day,
            })


        else:

            history.append({
                "date": day,
                "has_data": False,
                "completed": 0,
                "total": 0,
                "percentage": 0,
            })


    #mitjana ultims 7 dies

    days_with_data = [
        day["percentage"]
        for day in history
        if day["has_data"]
    ]


    if days_with_data:

        current_average = int(
            sum(days_with_data)
            / len(days_with_data)
        )

    else:

        current_average = 0


    #7 dies anteriors

    previous_trackings = HabitTracking.objects.filter(
        user_habit__user=user,
        date__range=[
            today - timedelta(days=13),
            today - timedelta(days=7)
        ]
    ).select_related(
        "user_habit",
        "user_habit__habit"
    )


    previous_percentages = []


    for i in range(13, 6, -1):

        day = today - timedelta(days=i)

        day_weekday = str(
            day.weekday()
        )


        #habits programats aquell dia
        scheduled_habits = [
            uh
            for uh in user_habits
            if day_weekday in uh.days.split(",")
        ]


        #registres d'aquell dia
        day_trackings = [
            tracking
            for tracking in previous_trackings
            if tracking.date == day
            and tracking.user_habit in scheduled_habits
        ]


        if day_trackings:

            total_day = len(
                day_trackings
            )

            completed_day = sum(
                1
                for tracking in day_trackings
                if tracking.progress
                >= tracking.user_habit.goal
            )

            percentage_day = int(
                (completed_day / total_day) * 100
            )

            previous_percentages.append(
                percentage_day
            )


    #mitjana de la setmana anterior
    if previous_percentages:

        previous_average = int(
            sum(previous_percentages)
            / len(previous_percentages)
        )

        trend_difference = (
            current_average
            - previous_average
        )

    else:

        previous_average = None
        trend_difference = None


    return render(request, "habits/estadistiques.html", {

        "user_habits": user_habits,
        "habit_trackings": habit_trackings,

        "completed": completed,
        "total": total,
        "percentage": percentage,

        "history": history,

        "current_average": current_average,
        "previous_average": previous_average,
        "trend_difference": trend_difference,
    })


@login_required
def set_habit_progress(request, tracking_id):

    tracking = get_object_or_404(
        HabitTracking,
        id=tracking_id,
        user_habit__user=request.user
    )

    if request.method == "POST":

        progress_value = request.POST.get("progress", "")

        try:
            progress = int(progress_value)

            #evitar valors negatius
            if progress < 0:
                progress = 0

            #evitar superar l'objectiu
            #evitar superar l'objectiu en habits de minim
            if tracking.user_habit.habit.habit_type != "maximum":

                if progress > tracking.user_habit.goal:
                    progress = tracking.user_habit.goal

            else:
                progress = min(progress, 2147483647)

            tracking.progress = progress
            tracking.save()

        except (ValueError, TypeError):
            pass

    if request.POST.get("from") == "detail":
        return redirect(
            "habit_detail",
            tracking_id=tracking_id
        )

    return redirect("dashboard")


@never_cache
@login_required
def edit_habits(request):
    user = request.user

    #habits generals i de l'usuari
    habits = Habit.objects.filter(
        Q(user__isnull=True) | Q(user=user)
    )

    user_habits = UserHabit.objects.filter(user=user)
    selected_ids = [uh.habit.id for uh in user_habits]

    #valors per defecte
    default_values = {
        "Hidratació": {
            "goal": 2,
            "unit": "litres",
        },
        "Alimentació": {
            "goal": 1800,
            "unit": "kcal",
        },
        "Exercici": {
            "goal": 5,
            "unit": "km",
        },
        "Descans": {
            "goal": 8,
            "unit": "hores",
        },
    }

    #configuracio de cada habit
    user_habits_dict = {
        uh.habit.id: uh
        for uh in user_habits
    }

    #valors del formulari
    for habit in habits:

        user_habit = user_habits_dict.get(habit.id)

        if user_habit:

            if (
                habit.name in default_values
                and user_habit.goal == 1
                and user_habit.unit == "unitats"
            ):
                habit.display_goal = default_values[habit.name]["goal"]
                habit.display_unit = default_values[habit.name]["unit"]

            else:
                habit.display_goal = user_habit.goal
                habit.display_unit = user_habit.unit

            #dies configurats
            habit.display_days = user_habit.days.split(",")

        elif habit.name in default_values:

            habit.display_goal = default_values[habit.name]["goal"]
            habit.display_unit = default_values[habit.name]["unit"]

            #tots els dies per defecte
            habit.display_days = [
                "0", "1", "2", "3", "4", "5", "6"
            ]

        else:

            habit.display_goal = ""
            habit.display_unit = ""

            #habits nous tots els dies
            habit.display_days = [
                "0", "1", "2", "3", "4", "5", "6"
            ]

    if request.method == "POST":

        new_habit_name = request.POST.get("new_habit")
        new_habit_icon = request.POST.get("new_habit_icon")
        new_habit_color = request.POST.get("new_habit_color")
        new_habit_type = request.POST.get("new_habit_type", "quantity")

        #validar el tipus d'habit
        if new_habit_type not in ["quantity", "maximum", "boolean"]:
            new_habit_type = "quantity"

        #crear habit personalitzat
        if new_habit_name:

            new_habit_name = new_habit_name.strip()

            habit_exists = Habit.objects.filter(
                Q(user__isnull=True) | Q(user=user),
                name__iexact=new_habit_name
            ).exists()

            if habit_exists:
                messages.error(
                    request,
                    "Ja existeix un hàbit amb aquest nom"
                )
                return redirect("edit_habits")

            icon_path = f"habits/icons/custom/{new_habit_icon}_{new_habit_color}.png"

            new_habit = Habit.objects.create(
            name=new_habit_name,
            icon=icon_path,
            user=user,
            habit_type=new_habit_type
            )

            #activar habit personalitzat per defecte
            UserHabit.objects.create(
            user=user,
            habit=new_habit,
            goal=1,
            unit="unitats",
            days="0,1,2,3,4,5,6"
            )

            messages.success(
                request,
                "Hàbit creat correctament"
            )

            return redirect("edit_habits")

        selected = request.POST.getlist("habits")

        #convertir ids a enters
        selected = list(map(int, selected))

        #eliminar habits desmarcats
        for uh in user_habits:
            if uh.habit.id not in selected:
                uh.delete()

        #crear o actualitzar habits
        for habit_id in selected:

            habit = get_object_or_404(
                Habit.objects.filter(
                    Q(user__isnull=True) | Q(user=user)
                ),
                id=habit_id
            )

            uh, _ = UserHabit.objects.get_or_create(
                user=user,
                habit=habit,
            )

            #quantitat
            goal_value = request.POST.get(
                f"goal_{habit_id}",
                "1"
            )

            #unitat
            unit_value = request.POST.get(
                f"unit_{habit_id}",
                "unitats"
            )

            #dies seleccionats
            days_value = request.POST.getlist(
                f"days_{habit_id}"
            )

            try:
                goal = int(goal_value)

                if goal < 1:
                    goal = 1

                uh.goal = goal

            except (ValueError, TypeError):
                uh.goal = 1

            if unit_value.strip():
                uh.unit = unit_value.strip()
            else:
                uh.unit = "unitats"

            #guardar dies
            if days_value:
                uh.days = ",".join(days_value)
            else:
                uh.days = "0,1,2,3,4,5,6"

            uh.save()

        messages.success(
            request,
            "Canvis desats correctament"
        )

        return redirect("dashboard")

    return render(request, "habits/edit_habits.html", {
        "habits": habits,
        "user_habits": user_habits,
        "selected": selected_ids,
    })
    
@login_required
def update_habit(request, tracking_id, action):
    tracking = get_object_or_404(
        HabitTracking,
        id=tracking_id,
        user_habit__user=request.user
    )

    habit_type = tracking.user_habit.habit.habit_type

    #sumar progres
    if action == "add":

        if habit_type == "maximum":
            tracking.progress = min(
                max(0, tracking.progress) + 1,
                2147483647
            )

        elif tracking.progress < tracking.user_habit.goal:
            tracking.progress += 1

    #restar progres
    elif action == "remove" and tracking.progress > 0:
        tracking.progress -= 1

    tracking.save()

    if request.GET.get("from") == "detail":
        return redirect("habit_detail", tracking_id=tracking_id)

    return redirect("dashboard")

@never_cache
@login_required
def habit_detail(request, tracking_id):

    tracking = get_object_or_404(
        HabitTracking,
        id=tracking_id,
        user_habit__user=request.user
    )

    user_habit = tracking.user_habit
    habit_name = user_habit.habit.name
    progress = tracking.progress

    goal = (
        tracking.user_habit.goal
        if tracking.user_habit.goal > 0
        else 1
    )

    percentage = int((progress / goal) * 100)

    if percentage > 100:
        percentage = 100


    #ultims 7 registres
    history = HabitTracking.objects.filter(
        user_habit=user_habit
    ).order_by("-date")[:7]


    #dies completats
    completed_dates = set(
        HabitTracking.objects.filter(
            completed_habit_filter(),
            user_habit=user_habit
        ).values_list("date", flat=True)
    )


    #dies programats
    scheduled_days = {
        int(day)
        for day in user_habit.days.split(",")
        if day.strip()
    }

    #si no hi ha dies, usar tots
    if not scheduled_days:
        scheduled_days = {0, 1, 2, 3, 4, 5, 6}


    #dia programat anterior
    def previous_scheduled_day(day):

        day -= timedelta(days=1)

        while day.weekday() not in scheduled_days:
            day -= timedelta(days=1)

        return day


    #ratxa actual

    today = date.today()

    #si avui esta completat, començar avui
    if (
        today.weekday() in scheduled_days
        and today in completed_dates
    ):
        current_day = today

    else:
        #si no, mirar l'ultim dia programat
        current_day = previous_scheduled_day(today)


    streak = 0

    while current_day in completed_dates:

        streak += 1

        current_day = previous_scheduled_day(
            current_day
        )


    #millor ratxa

    completed_scheduled_dates = sorted(
        day
        for day in completed_dates
        if day.weekday() in scheduled_days
    )

    best_streak = 0
    temporary_streak = 0
    previous_day = None


    for completed_day in completed_scheduled_dates:

        if previous_day is None:

            temporary_streak = 1

        elif previous_scheduled_day(completed_day) == previous_day:

            temporary_streak += 1

        else:

            temporary_streak = 1


        if temporary_streak > best_streak:
            best_streak = temporary_streak

        previous_day = completed_day


    return render(request, "habits/habit_detail.html", {
        "tracking": tracking,
        "progress": progress,
        "goal": goal,
        "percentage": percentage,
        "habit_name": habit_name,
        "history": history,
        "streak": streak,
        "best_streak": best_streak,
    })

@login_required
def logout_view(request):
    logout(request)
    return redirect('home')
