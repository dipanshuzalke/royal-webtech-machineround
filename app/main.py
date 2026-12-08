
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.database import Base, engine, get_db, SessionLocal
from app.models import (
    Organization, User, PhysicalNode,
    VirtualMachine, SchedulerState
)
from app.schemas import (
    RegisterSchema, LoginSchema,
    NodeSchema, VMSchema
)
from app.auth import (
    hash_password, verify_password,
    create_access_token, get_current_user,
    require_roles
)
from app.scheduler import select_node

app = FastAPI(
    title="Mini Cloud Infrastructure API",
    description="Multi-tenant VM and resource management system",
    version="1.0.0"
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
finally:
    db.close()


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

        return {
            "message": "Organization registered successfully",
            "access_token": create_access_token({
                "sub": str(user.id)
            }),
            "token_type": "bearer"
        }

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

    token = create_access_token({
        "sub": str(user.id)
    })

    return {
        "access_token": token,
        "token_type": "bearer"
    }


@app.get("/auth/me")
def get_profile(user=Depends(get_current_user)):

    return {
        "id": user.id,
        "email": user.email,
        "organization_id": user.organization_id,
        "role": user.role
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
        "node_id": node.id
    }


@app.get("/nodes")
def get_nodes(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):

    nodes = db.query(PhysicalNode).order_by(
        PhysicalNode.id
    ).all()

    result = []

    for node in nodes:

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

        result.append({
            "id": node.id,
            "name": node.name,
            "total_cpu": node.total_cpu,
            "used_cpu": used_cpu,
            "free_cpu": node.total_cpu - used_cpu,
            "total_ram": node.total_ram,
            "used_ram": used_ram,
            "free_ram": node.total_ram - used_ram
        })

    return result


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

        node_data = []

        for node in nodes:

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

            node_data.append({
                "id": node.id,
                "name": node.name,
                "total_cpu": node.total_cpu,
                "total_ram": node.total_ram,
                "used_cpu": used_cpu,
                "used_ram": used_ram,
                "free_cpu": node.total_cpu - used_cpu,
                "free_ram": node.total_ram - used_ram
            })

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

    except Exception:
        db.rollback()
        raise


@app.get("/vms")
def get_vms(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):

    vms = db.query(VirtualMachine).filter(
        VirtualMachine.organization_id == user.organization_id
    ).all()

    return [
        {
            "id": vm.id,
            "name": vm.name,
            "node_id": vm.node_id,
            "cpu": vm.cpu,
            "ram": vm.ram,
            "status": vm.status
        }
        for vm in vms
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

        node_data = []

        for node in nodes:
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

            node_data.append({
                "id": node.id,
                "name": node.name,
                "total_cpu": node.total_cpu,
                "total_ram": node.total_ram,
                "used_cpu": used_cpu,
                "used_ram": used_ram,
                "free_cpu": node.total_cpu - used_cpu,
                "free_ram": node.total_ram - used_ram
            })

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

    except Exception:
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

    return {
        "algorithms": [
            "first_fit",
            "best_fit",
            "least_loaded",
            "round_robin"
        ]
    }
