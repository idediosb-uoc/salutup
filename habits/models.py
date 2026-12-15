from django.db import models
from django.contrib.auth.models import User


#class dels habits
class Habit(models.Model):
    name = models.CharField(max_length=100)
    icon = models.CharField(max_length=200, blank=True)

    #usuari que ha creat l'habit, si esta buit es general
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    habit_type = models.CharField(
        max_length=20,
        default="quantity"
    )

    def __str__(self):
        return self.name


#class dels habits de cada usuari
class UserHabit(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    habit = models.ForeignKey(Habit, on_delete=models.CASCADE)
    goal = models.IntegerField(default=1)
    unit = models.CharField(max_length=30, default="unitats")

    #dies de la setmana de l'habit
    days = models.CharField(
        max_length=20,
        default="0,1,2,3,4,5,6"
    )

    def __str__(self):
        return f"{self.user.username} - {self.habit.name}"


#class del progres de cada habit
class HabitTracking(models.Model):
    user_habit = models.ForeignKey(UserHabit, on_delete=models.CASCADE)
    date = models.DateField(auto_now_add=True)
    progress = models.IntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user_habit', 'date'],
                name='unique_user_habit_date'
            )
        ]
    
    def __str__(self):
        return f"{self.user_habit} - {self.progress}"