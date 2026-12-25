import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin


class StudentManager(BaseUserManager):
    def create_user(self, learner_code, **extra_fields):
        if not learner_code:
            raise ValueError("The Learner Code must be set")
        user = self.model(learner_code=learner_code, **extra_fields)
        user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, learner_code, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(learner_code, **extra_fields)


class Student(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    learner_code = models.CharField(max_length=20, unique=True, db_index=True)
    local_identifier = models.CharField(max_length=50, blank=True, default="")
    class_level = models.CharField(max_length=20, default="SS2")

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)

    objects = StudentManager()

    USERNAME_FIELD = "learner_code"
    REQUIRED_FIELDS = ["local_identifier", "class_level"]

    def __str__(self):
        return f"{self.learner_code} ({self.local_identifier})"