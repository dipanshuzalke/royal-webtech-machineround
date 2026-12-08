from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.database import Base, engine, get_db, SessionLocal
from app.models import (
    Organization, User, PhysicalNode,
    VirtualMachine, SchedulerState
)
from app.schemas import (
    RegisterSchema, LoginSchema, InviteUserSchema,
    NodeSchema, VMSchema
)
from app.auth import (
    hash_password, verify_password,
    create_access_token, get_current_user,
    require_roles
)
from app.scheduler import select_node, ALGORITHMS

app = FastAPI(
    title="Mini Cloud Infrastructure API",
    description="Multi-tenant VM and resource management system",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

db = SessionLocal()

try:
    state = db.query(SchedulerState).filter(
        SchedulerState.id == 1
    ).first()

    if not state:
        db.add(
            SchedulerState(
                id=1,
                rotation_index=0
            )
        )
        db.commit()
    if db.query(PhysicalNode).count() == 0:
        db.add_all([
            PhysicalNode(name="edge-alpha", total_cpu=8, total_ram=16),
            PhysicalNode(name="core-bravo", total_cpu=12, total_ram=32),
            PhysicalNode(name="bulk-charlie", total_cpu=16, total_ram=24),
        ])
        db.commit()
finally:
    db.close()


def token_payload(user: User, organization_name: str | None = None):
    return {
        "access_token": create_access_token({"sub": str(user.id)}),
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "organization_id": user.organization_id,
            "organization_name": organization_name,
            "role": user.role,
        },
    }


def node_usage(db: Session, node: PhysicalNode):
    used_cpu = db.query(
        func.coalesce(func.sum(VirtualMachine.cpu), 0)
    ).filter(
        VirtualMachine.node_id == node.id,
        VirtualMachine.status == "running"
    ).scalar()

    used_ram = db.query(
        func.coalesce(func.sum(VirtualMachine.ram), 0)
    ).filter(
        VirtualMachine.node_id == node.id,
        VirtualMachine.status == "running"
    ).scalar()

    return {
        "id": node.id,
        "name": node.name,
        "total_cpu": node.total_cpu,
        "used_cpu": used_cpu,
        "free_cpu": node.total_cpu - used_cpu,
        "total_ram": node.total_ram,
        "used_ram": used_ram,
        "free_ram": node.total_ram - used_ram,
    }


@app.get("/")
def home():
    return {
        "message": "Mini Cloud Infrastructure API",
        "docs": "/docs"
    }


@app.post("/auth/register", status_code=201)
def register(data: RegisterSchema, db: Session = Depends(get_db)):

    try:
        organization = Organization(
            name=data.organization_name
        )

        db.add(organization)
        db.flush()

        user = User(
            email=data.email.lower(),
            password=hash_password(data.password),
            organization_id=organization.id,
            role="admin"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        payload = token_payload(user, organization.name)
        payload["message"] = "Organization registered successfully"
        return payload

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Organization or email already exists"
        )


@app.post("/auth/login")
def login(data: LoginSchema, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.email == data.email.lower()
    ).first()

    if not user or not verify_password(
        data.password, user.password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    org = db.query(Organization).filter(
        Organization.id == user.organization_id
    ).first()

    return token_payload(user, org.name if org else None)


@app.get("/auth/me")
def get_profile(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    org = db.query(Organization).filter(
        Organization.id == user.organization_id
    ).first()

    return {
        "id": user.id,
        "email": user.email,
        "organization_id": user.organization_id,
        "organization_name": org.name if org else None,
        "role": user.role
    }


@app.get("/users")
def list_users(
    db: Session = Depends(get_db),
    user=Depends(require_roles("admin"))
):
    members = db.query(User).filter(
        User.organization_id == user.organization_id
    ).order_by(User.id).all()

    return [
        {
            "id": member.id,
            "email": member.email,
            "role": member.role,
        }
        for member in members
    ]


@app.post("/users", status_code=201)
def invite_user(
    data: InviteUserSchema,
    db: Session = Depends(get_db),
    user=Depends(require_roles("admin"))
):
    member = User(
        email=data.email.lower(),
        password=hash_password(data.password),
        organization_id=user.organization_id,
        role=data.role,
    )
    db.add(member)

    try:
        db.commit()
        db.refresh(member)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email already exists"
        )

    return {
        "message": "User added to organization",
        "id": member.id,
        "email": member.email,
        "role": member.role,
    }



@app.post("/nodes", status_code=201)
def create_node(
    data: NodeSchema,
    db: Session = Depends(get_db),
    user=Depends(require_roles("admin"))
):

    node = PhysicalNode(
        name=data.name,
        total_cpu=data.total_cpu,
        total_ram=data.total_ram
    )

    db.add(node)

    try:
        db.commit()
        db.refresh(node)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Node name already exists"
        )

    return {
        "message": "Node created successfully",
        "node_id": node.id,
        "name": node.name,
        "total_cpu": node.total_cpu,
        "total_ram": node.total_ram,
    }


@app.get("/nodes")
def get_nodes(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):

    nodes = db.query(PhysicalNode).order_by(
        PhysicalNode.id
    ).all()

    return [node_usage(db, node) for node in nodes]


@app.post("/vms", status_code=201)
def create_vm(
    data: VMSchema,
    db: Session = Depends(get_db),
    user=Depends(require_roles("admin", "operator"))
):

    try:
        # Lock physical nodes in a consistent order.
        # This serializes competing VM allocations.
        nodes = db.query(PhysicalNode).order_by(
            PhysicalNode.id
        ).with_for_update().all()

        if not nodes:
            raise HTTPException(
                status_code=409,
                detail="No physical nodes registered"
            )

        node_data = [node_usage(db, node) for node in nodes]

        state = db.query(SchedulerState).filter(
            SchedulerState.id == 1
        ).with_for_update().first()

        if not state:
            state = SchedulerState(
                id=1,
                rotation_index=0
            )
            db.add(state)
            db.flush()

        selected = select_node(
            node_data,
            data.cpu,
            data.ram,
            data.algorithm,
            state.rotation_index
        )

        if not selected:
            raise HTTPException(
                status_code=409,
                detail="Insufficient CPU or RAM resources"
            )

        vm = VirtualMachine(
            name=data.name,
            organization_id=user.organization_id,
            node_id=selected["id"],
            cpu=data.cpu,
            ram=data.ram,
            status="running"
        )

        db.add(vm)

        if data.algorithm == "round_robin":
            state.rotation_index += 1

        db.commit()
        db.refresh(vm)

        return {
            "message": "VM allocated successfully",
            "vm_id": vm.id,
            "vm_name": vm.name,
            "node": selected["name"],
            "cpu": vm.cpu,
            "ram": vm.ram,
            "algorithm": data.algorithm,
            "status": vm.status
        }

    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="VM name already exists in this organization"
        )


@app.get("/vms")
def get_vms(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):

    vms = db.query(VirtualMachine, PhysicalNode).outerjoin(
        PhysicalNode, VirtualMachine.node_id == PhysicalNode.id
    ).filter(
        VirtualMachine.organization_id == user.organization_id
    ).order_by(VirtualMachine.id).all()

    return [
        {
            "id": vm.id,
            "name": vm.name,
            "node_id": vm.node_id,
            "node_name": node.name if node else None,
            "cpu": vm.cpu,
            "ram": vm.ram,
            "status": vm.status
        }
        for vm, node in vms
    ]


@app.post("/vms/{vm_id}/stop")
def stop_vm(
    vm_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_roles("admin", "operator"))
):

    vm = db.query(VirtualMachine).filter(
        VirtualMachine.id == vm_id,
        VirtualMachine.organization_id == user.organization_id
    ).first()

    if not vm:
        raise HTTPException(404, "VM not found")

    vm.status = "stopped"
    db.commit()

    return {"message": "VM stopped successfully"}


@app.post("/vms/{vm_id}/start")
def start_vm(
    vm_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_roles("admin", "operator"))
):

    try:
        nodes = db.query(PhysicalNode).order_by(
            PhysicalNode.id
        ).with_for_update().all()

        vm = db.query(VirtualMachine).filter(
            VirtualMachine.id == vm_id,
            VirtualMachine.organization_id == user.organization_id
        ).first()

        if not vm:
            raise HTTPException(404, "VM not found")

        if vm.status == "running":
            return {"message": "VM is already running"}

        node_data = [node_usage(db, node) for node in nodes]

        selected = select_node(
            node_data, vm.cpu, vm.ram, "least_loaded"
        )

        if not selected:
            raise HTTPException(
                status_code=409,
                detail="Insufficient resources to restart VM"
            )

        vm.node_id = selected["id"]
        vm.status = "running"

        db.commit()

        return {
            "message": "VM restarted successfully",
            "node": selected["name"]
        }

    except HTTPException:
        db.rollback()
        raise


@app.delete("/vms/{vm_id}")
def delete_vm(
    vm_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_roles("admin", "operator"))
):

    vm = db.query(VirtualMachine).filter(
        VirtualMachine.id == vm_id,
        VirtualMachine.organization_id == user.organization_id
    ).first()

    if not vm:
        raise HTTPException(404, "VM not found")

    db.delete(vm)
    db.commit()

    return {"message": "VM deleted successfully"}


@app.get("/scheduler/algorithms")
def get_algorithms(user=Depends(get_current_user)):
    return {"algorithms": ALGORITHMS}
