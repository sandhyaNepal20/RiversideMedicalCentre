from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.sqlite import TIME
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

APPOINTMENT_STATUSES = ("Scheduled", "Completed", "Cancelled", "NoShow")
PROFESSIONAL_ROLES = ("GP", "Nurse", "Healthcare Assistant", "Physiotherapist", "Pharmacist")
USER_ROLES = ("admin", "receptionist", "clinician")

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

ClockTime = TIME(storage_format="%(hour)02d:%(minute)02d", regexp=r"(\d{2}):(\d{2})")


def one_of(column, values):
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


professional_specialisms = Table(
    "professional_specialisms",
    Base.metadata,
    Column("professional_id", ForeignKey("healthcare_professionals.id", ondelete="CASCADE"), primary_key=True),
    Column("specialism_id", ForeignKey("specialisms.id", ondelete="RESTRICT"), primary_key=True),
)

professional_services = Table(
    "professional_services",
    Base.metadata,
    Column("professional_id", ForeignKey("healthcare_professionals.id", ondelete="CASCADE"), primary_key=True),
    Column("service_id", ForeignKey("services.id", ondelete="RESTRICT"), primary_key=True),
)


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint("length(nhs_number) = 10 AND nhs_number NOT GLOB '*[^0-9]*'", name="nhs_number_format"),
        CheckConstraint("length(trim(first_name)) > 0", name="first_name_not_blank"),
        CheckConstraint("length(trim(last_name)) > 0", name="last_name_not_blank"),
        CheckConstraint("date(date_of_birth) IS NOT NULL", name="date_of_birth_valid"),
        CheckConstraint("registration_date >= date_of_birth", name="registered_after_birth"),
        CheckConstraint("email IS NULL OR email LIKE '%_@_%._%'", name="email_format"),
        CheckConstraint("is_active IN (0, 1)", name="is_active_flag"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nhs_number: Mapped[str] = mapped_column(String(10), unique=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    date_of_birth: Mapped[date]
    address_line: Mapped[Optional[str]] = mapped_column(String(255))
    city: Mapped[Optional[str]] = mapped_column(String(100))
    postcode: Mapped[Optional[str]] = mapped_column(String(10))
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    registration_date: Mapped[date]
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())

    appointments: Mapped[list["Appointment"]] = relationship(back_populates="patient", passive_deletes="all")

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class Specialism(Base):
    __tablename__ = "specialisms"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("duration_minutes BETWEEN 5 AND 240", name="duration_range"),
        CheckConstraint("is_active IN (0, 1)", name="is_active_flag"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    service_name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text)
    duration_minutes: Mapped[int]
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("1"))

    appointments: Mapped[list["Appointment"]] = relationship(back_populates="service", passive_deletes="all")


class HealthcareProfessional(Base):
    __tablename__ = "healthcare_professionals"
    __table_args__ = (
        CheckConstraint(one_of("role", PROFESSIONAL_ROLES), name="role_allowed"),
        CheckConstraint("is_active IN (0, 1)", name="is_active_flag"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("1"))

    specialisms: Mapped[list[Specialism]] = relationship(secondary=professional_specialisms, passive_deletes=True)
    services: Mapped[list[Service]] = relationship(secondary=professional_services, passive_deletes=True)
    availability: Mapped[list["ProfessionalAvailability"]] = relationship(
        back_populates="professional", passive_deletes=True, order_by="ProfessionalAvailability.available_date"
    )
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="professional", passive_deletes="all")
    user_account: Mapped[Optional["User"]] = relationship(back_populates="professional")

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class ProfessionalAvailability(Base):
    __tablename__ = "professional_availability"
    __table_args__ = (
        CheckConstraint("start_time < end_time", name="start_before_end"),
        CheckConstraint("date(available_date) IS NOT NULL", name="date_valid"),
        UniqueConstraint("professional_id", "available_date", "start_time"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    professional_id: Mapped[int] = mapped_column(ForeignKey("healthcare_professionals.id", ondelete="CASCADE"))
    available_date: Mapped[date]
    start_time: Mapped[time] = mapped_column(ClockTime)
    end_time: Mapped[time] = mapped_column(ClockTime)

    professional: Mapped[HealthcareProfessional] = relationship(back_populates="availability")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(one_of("role", USER_ROLES), name="role_allowed"),
        CheckConstraint("length(username) >= 3", name="username_length"),
        CheckConstraint("role <> 'clinician' OR professional_id IS NOT NULL", name="clinician_has_professional"),
        CheckConstraint("failed_logins >= 0", name="failed_logins_positive"),
        CheckConstraint("is_active IN (0, 1)", name="is_active_flag"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    professional_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("healthcare_professionals.id", ondelete="RESTRICT"), unique=True
    )
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("1"))
    failed_logins: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    locked_until: Mapped[Optional[datetime]]
    last_login_at: Mapped[Optional[datetime]]
    created_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())

    professional: Mapped[Optional[HealthcareProfessional]] = relationship(back_populates="user_account")


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["professional_id", "service_id"],
            ["professional_services.professional_id", "professional_services.service_id"],
            name="fk_appointments_professional_service",
            ondelete="RESTRICT",
        ),
        CheckConstraint(one_of("status", APPOINTMENT_STATUSES), name="status_allowed"),
        CheckConstraint("date(appointment_date) IS NOT NULL", name="date_valid"),
        Index(
            "uq_appointments_active_slot",
            "professional_id",
            "appointment_date",
            "appointment_time",
            unique=True,
            sqlite_where=text("status <> 'Cancelled'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="RESTRICT"))
    professional_id: Mapped[int] = mapped_column(ForeignKey("healthcare_professionals.id", ondelete="RESTRICT"))
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="RESTRICT"))
    booked_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    appointment_date: Mapped[date]
    appointment_time: Mapped[time] = mapped_column(ClockTime)
    status: Mapped[str] = mapped_column(String(20), default="Scheduled", server_default="Scheduled")
    created_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())
    updated_at: Mapped[Optional[datetime]]

    patient: Mapped[Patient] = relationship(back_populates="appointments")
    professional: Mapped[HealthcareProfessional] = relationship(back_populates="appointments")
    service: Mapped[Service] = relationship(back_populates="appointments")
    booked_by: Mapped[User] = relationship()
    record: Mapped[Optional["AppointmentRecord"]] = relationship(back_populates="appointment", passive_deletes="all")

    @property
    def starts_at(self):
        return datetime.combine(self.appointment_date, self.appointment_time)

    @property
    def ends_at(self):
        return self.starts_at + timedelta(minutes=self.service.duration_minutes)


class AppointmentRecord(Base):
    __tablename__ = "appointment_records"
    __table_args__ = (
        CheckConstraint("length(trim(outcome)) > 0", name="outcome_not_blank"),
        CheckConstraint("follow_up_date IS NULL OR follow_up_required = 1", name="follow_up_date_needs_flag"),
        CheckConstraint("follow_up_required IN (0, 1)", name="follow_up_flag"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id", ondelete="RESTRICT"), unique=True)
    outcome: Mapped[str] = mapped_column(String(255))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    follow_up_required: Mapped[bool] = mapped_column(default=False, server_default=text("0"))
    follow_up_date: Mapped[Optional[date]]
    recorded_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    recorded_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())

    appointment: Mapped[Appointment] = relationship(back_populates="record")
    recorded_by: Mapped[User] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    username: Mapped[Optional[str]] = mapped_column(String(50))
    action: Mapped[str] = mapped_column(String(50))
    table_name: Mapped[Optional[str]] = mapped_column(String(50))
    record_id: Mapped[Optional[int]]
    details: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())
