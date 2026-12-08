
from sqlalchemy import (
    Column, Integer, String, ForeignKey,
    DateTime, CheckConstraint, UniqueConstraint
)
from sqlalchemy.sql import func
from app.database import Base


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(150), unique=True, nullable=False)
    password = Column(String(255), nullable=False)

    organization_id = Column(
        Integer,
        ForeignKey("organizations.id"),
        nullable=False
    )

    role = Column(
    String(20),
    default="admin",
    nullable=False
    )


class PhysicalNode(Base):
    __tablename__ = "physical_nodes"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)

    total_cpu = Column(Integer, nullable=False)
    total_ram = Column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("total_cpu > 0"),
        CheckConstraint("total_ram > 0"),
    )


class VirtualMachine(Base):
    __tablename__ = "virtual_machines"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)

    organization_id = Column(
        Integer,
        ForeignKey("organizations.id"),
        nullable=False
    )

    node_id = Column(
        Integer,
        ForeignKey("physical_nodes.id"),
        nullable=True
    )

    cpu = Column(Integer, nullable=False)
    ram = Column(Integer, nullable=False)

    status = Column(String(20), default="running", nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("cpu > 0"),
        CheckConstraint("ram > 0"),
        UniqueConstraint("organization_id", "name"),
    )


class SchedulerState(Base):
    __tablename__ = "scheduler_state"

    id = Column(Integer, primary_key=True, default=1)
    rotation_index = Column(Integer, default=0, nullable=False)
