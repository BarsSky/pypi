"""
Тесты для моделей данных.

Проверяют корректность моделей SQLAlchemy, relationships и методов.
"""
import pytest
import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import select, func

from app.models.user import User
from app.models.package import Package, PackageVersion
from app.models.sync_job import SyncJob, SyncStatus
from app.models.patch import Patch, PatchPackage, PatchStatus
from app.models.allowlist import AllowlistItem
from app.models.blocklist import BlocklistItem
from app.models.audit_log import AuditLog


class TestUserModel:
    """Тесты для модели User"""
    
    def test_create_user(self, test_user):
        """Создание пользователя"""
        assert test_user.username == "testuser"
        assert test_user.role == "user"
        assert test_user.is_active is True
        assert isinstance(test_user.id, uuid.UUID)
    
    def test_user_repr(self, test_user):
        """Метод __repr__"""
        expected = f"<User(id={test_user.id}, username={test_user.username}, role={test_user.role})>"
        assert repr(test_user) == expected
    
    def test_user_str(self, test_user):
        """Метод __str__"""
        assert str(test_user) == test_user.username
    
    def test_user_is_admin_property(self, test_user, admin_user):
        """Свойство is_admin"""
        assert test_user.is_admin is False
        assert admin_user.is_admin is True
    
    def test_user_update_last_login(self, test_user):
        """Метод update_last_login"""
        before = test_user.last_login
        test_user.update_last_login()
        after = test_user.last_login
        
        assert before is None or after > before
        assert after.tzinfo is not None  # timezone aware
    
    def test_user_relationships(self, db_session, test_user):
        """Relationships с SyncJob и AuditLog"""
        # Создаем sync job для пользователя
        sync_job = SyncJob(
            created_by=test_user.id,
            status=SyncStatus.PENDING,
        )
        db_session.add(sync_job)
        
        # Создаем audit log для пользователя
        audit_log = AuditLog(
            user_id=test_user.id,
            action="test_action",
        )
        db_session.add(audit_log)
        
        await db_session.commit()
        
        # Проверяем relationships
        assert len(test_user.sync_jobs) == 1
        assert len(test_user.audit_logs) == 1


class TestPackageModel:
    """Тесты для модели Package"""
    
    @pytest.mark.asyncio
    async def test_create_package(self, db_session):
        """Создание пакета"""
        package = Package(
            name="test-package",
            description="Test package description",
            is_active=True,
        )
        db_session.add(package)
        await db_session.commit()
        
        assert package.name == "test-package"
        assert package.is_active is True
        assert isinstance(package.id, uuid.UUID)
    
    def test_package_repr(self):
        """Метод __repr__"""
        package = Package(name="test-package")
        expected = f"<Package(id={package.id}, name={package.name}, active={package.is_active})>"
        assert repr(package) == expected
    
    def test_package_str(self):
        """Метод __str__"""
        package = Package(name="test-package")
        assert str(package) == "test-package"
    
    def test_package_version_count(self):
        """Свойство version_count"""
        package = Package(name="test-package")
        package.versions = [
            PackageVersion(version="1.0.0", filename="test-1.0.0.tar.gz", file_type="sdist"),
            PackageVersion(version="2.0.0", filename="test-2.0.0.tar.gz", file_type="sdist"),
        ]
        
        assert package.version_count == 2
    
    def test_package_mark_synced(self):
        """Метод mark_synced"""
        package = Package(name="test-package")
        before = package.last_sync
        
        package.mark_synced()
        
        assert package.last_sync is not None
        assert package.last_sync.tzinfo is not None
        assert before is None or package.last_sync > before
    
    @pytest.mark.asyncio
    async def test_package_cascade_delete(self, db_session):
        """Каскадное удаление версий при удалении пакета"""
        package = Package(name="test-package")
        db_session.add(package)
        await db_session.commit()
        
        version = PackageVersion(
            package_id=package.id,
            version="1.0.0",
            filename="test-1.0.0.tar.gz",
            file_type="sdist",
        )
        db_session.add(version)
        await db_session.commit()
        
        # Удаляем пакет
        await db_session.delete(package)
        await db_session.commit()
        
        # Проверяем что версия тоже удалена
        result = await db_session.execute(
            select(PackageVersion).where(PackageVersion.package_id == package.id)
        )
        assert result.scalar_one_or_none() is None


class TestPackageVersionModel:
    """Тесты для модели PackageVersion"""
    
    def test_create_version(self):
        """Создание версии пакета"""
        version = PackageVersion(
            package_id=uuid.uuid4(),
            version="1.0.0",
            filename="test-1.0.0.tar.gz",
            file_type="sdist",
            file_size=12345,
            sha256="a" * 64,
        )
        
        assert version.version == "1.0.0"
        assert version.file_size == 12345
        assert len(version.sha256) == 64
    
    def test_version_repr(self):
        """Метод __repr__"""
        package = Package(name="test-package")
        version = PackageVersion(
            version="1.0.0",
            filename="test-1.0.0.tar.gz",
            file_type="sdist",
        )
        version.package = package
        
        expected = f"<PackageVersion(id={version.id}, package={package.name}, version={version.version})>"
        assert repr(version) == expected
    
    def test_version_str(self):
        """Метод __str__"""
        package = Package(name="test-package")
        version = PackageVersion(
            version="1.0.0",
            filename="test-1.0.0.tar.gz",
            file_type="sdist",
        )
        version.package = package
        
        assert str(version) == "test-package==1.0.0"
    
    def test_version_is_wheel(self):
        """Свойство is_wheel"""
        wheel = PackageVersion(file_type="bdist_wheel")
        sdist = PackageVersion(file_type="sdist")
        
        assert wheel.is_wheel is True
        assert sdist.is_wheel is False
    
    def test_version_is_sdist(self):
        """Свойство is_sdist"""
        wheel = PackageVersion(file_type="bdist_wheel")
        sdist = PackageVersion(file_type="sdist")
        
        assert sdist.is_sdist is True
        assert wheel.is_sdist is False


class TestSyncJobModel:
    """Тесты для модели SyncJob"""
    
    def test_create_sync_job(self):
        """Создание задания синхронизации"""
        job = SyncJob(
            status=SyncStatus.PENDING,
            total_packages=100,
        )
        
        assert job.status == SyncStatus.PENDING
        assert job.total_packages == 100
        assert job.downloaded_packages == 0
    
    def test_sync_job_repr(self):
        """Метод __repr__"""
        job = SyncJob(status=SyncStatus.RUNNING)
        expected = f"<SyncJob(id={job.id}, status={job.status.value})>"
        assert repr(job) == expected
    
    def test_sync_job_str(self):
        """Метод __str__"""
        job = SyncJob(status=SyncStatus.COMPLETED)
        assert str(job) == f"SyncJob #{job.id} - completed"
    
    def test_sync_job_progress(self):
        """Свойство progress"""
        job = SyncJob(total_packages=100, downloaded_packages=50)
        assert job.progress == 50.0
        
        job_empty = SyncJob(total_packages=0)
        assert job_empty.progress == 0.0
        
        job_complete = SyncJob(total_packages=100, downloaded_packages=100)
        assert job_complete.progress == 100.0
    
    def test_sync_job_status_properties(self):
        """Свойства статуса"""
        job_running = SyncJob(status=SyncStatus.RUNNING)
        job_completed = SyncJob(status=SyncStatus.COMPLETED)
        job_failed = SyncJob(status=SyncStatus.FAILED)
        
        assert job_running.is_running is True
        assert job_completed.is_completed is True
        assert job_failed.is_failed is True
    
    def test_sync_job_mark_started(self):
        """Метод mark_started"""
        job = SyncJob(status=SyncStatus.PENDING)
        before = job.started_at
        
        job.mark_started()
        
        assert job.status == SyncStatus.RUNNING
        assert job.started_at is not None
        assert job.started_at.tzinfo is not None
    
    def test_sync_job_mark_completed(self):
        """Метод mark_completed"""
        job = SyncJob(status=SyncStatus.RUNNING)
        
        job.mark_completed(total=150)
        
        assert job.status == SyncStatus.COMPLETED
        assert job.completed_at is not None
        assert job.total_packages == 150
    
    def test_sync_job_mark_failed(self):
        """Метод mark_failed"""
        job = SyncJob(status=SyncStatus.RUNNING)
        error_msg = "Connection timeout"
        
        job.mark_failed(error_msg)
        
        assert job.status == SyncStatus.FAILED
        assert job.completed_at is not None
        assert job.error_message == error_msg
    
    def test_sync_job_mark_cancelled(self):
        """Метод mark_cancelled"""
        job = SyncJob(status=SyncStatus.RUNNING)
        
        job.mark_cancelled()
        
        assert job.status == SyncStatus.CANCELLED
        assert job.completed_at is not None
    
    def test_sync_job_update_progress(self):
        """Метод update_progress"""
        job = SyncJob(status=SyncStatus.RUNNING)
        
        job.update_progress(current="requests", downloaded=25, total=100)
        
        assert job.current_package == "requests"
        assert job.downloaded_packages == 25
        assert job.total_packages == 100
    
    def test_sync_status_enum_terminal(self):
        """Свойство is_terminal у SyncStatus"""
        assert SyncStatus.COMPLETED.is_terminal is True
        assert SyncStatus.FAILED.is_terminal is True
        assert SyncStatus.CANCELLED.is_terminal is True
        assert SyncStatus.PENDING.is_terminal is False
        assert SyncStatus.RUNNING.is_terminal is False
    
    def test_sync_status_enum_active(self):
        """Свойство is_active у SyncStatus"""
        assert SyncStatus.PENDING.is_active is True
        assert SyncStatus.RUNNING.is_active is True
        assert SyncStatus.COMPLETED.is_active is False
        assert SyncStatus.FAILED.is_active is False
        assert SyncStatus.CANCELLED.is_active is False


class TestPatchModel:
    """Тесты для модели Patch"""
    
    def test_create_patch(self):
        """Создание патча"""
        patch = Patch(
            name="test-patch",
            time_window=24,
            include_dependencies=True,
        )
        
        assert patch.name == "test-patch"
        assert patch.status == PatchStatus.PENDING
        assert patch.time_window == 24
        assert patch.include_dependencies is True
    
    def test_patch_repr(self):
        """Метод __repr__"""
        patch = Patch(name="test-patch", status=PatchStatus.GENERATING)
        expected = f"<Patch(id={patch.id}, name={patch.name}, status={patch.status.value})>"
        assert repr(patch) == expected
    
    def test_patch_str(self):
        """Метод __str__"""
        patch = Patch(name="test-patch")
        assert str(patch) == f"Patch #{patch.id} - {patch.name}"
    
    def test_patch_status_properties(self):
        """Свойства статуса"""
        patch_completed = Patch(status=PatchStatus.COMPLETED)
        patch_failed = Patch(status=PatchStatus.FAILED)
        patch_pending = Patch(status=PatchStatus.PENDING)
        
        assert patch_completed.is_completed is True
        assert patch_failed.is_failed is True
        assert patch_pending.is_completed is False
    
    def test_patch_mark_generating(self):
        """Метод mark_generating"""
        patch = Patch(status=PatchStatus.PENDING)
        
        patch.mark_generating()
        
        assert patch.status == PatchStatus.GENERATING
    
    def test_patch_mark_completed(self):
        """Метод mark_completed"""
        patch = Patch(status=PatchStatus.GENERATING)
        
        patch.mark_completed(archive_path="/path/to/archive.tar.gz", archive_size=1024)
        
        assert patch.status == PatchStatus.COMPLETED
        assert patch.archive_path == "/path/to/archive.tar.gz"
        assert patch.archive_size == 1024
    
    def test_patch_mark_failed(self):
        """Метод mark_failed"""
        patch = Patch(status=PatchStatus.GENERATING)
        
        patch.mark_failed("Generation error")
        
        assert patch.status == PatchStatus.FAILED
        assert patch.error_message == "Generation error"
    
    def test_patch_package_count(self):
        """Свойство package_count"""
        patch = Patch(name="test-patch")
        patch.packages = [
            PatchPackage(package_version_id=uuid.uuid4()),
            PatchPackage(package_version_id=uuid.uuid4()),
        ]
        
        assert patch.package_count == 2


class TestAllowlistItemModel:
    """Тесты для модели AllowlistItem"""
    
    def test_create_allowlist_item(self):
        """Создание элемента allowlist"""
        item = AllowlistItem(
            package_name="requests",
            version_constraint=">=2.0.0",
        )
        
        assert item.package_name == "requests"
        assert item.version_constraint == ">=2.0.0"
    
    def test_allowlist_item_repr(self):
        """Метод __repr__"""
        item = AllowlistItem(package_name="requests")
        expected = f"<AllowlistItem(id={item.id}, package={item.package_name})>"
        assert repr(item) == expected
    
    def test_allowlist_item_str(self):
        """Метод __str__ с ограничением"""
        item = AllowlistItem(
            package_name="requests",
            version_constraint=">=2.0.0",
        )
        assert str(item) == "requests>=2.0.0"
    
    def test_allowlist_item_str_no_constraint(self):
        """Метод __str__ без ограничения"""
        item = AllowlistItem(package_name="requests")
        assert str(item) == "requests"


class TestBlocklistItemModel:
    """Тесты для модели BlocklistItem"""
    
    def test_create_blocklist_item(self):
        """Создание элемента blocklist"""
        item = BlocklistItem(
            package_name="malicious-package",
            reason="Security vulnerability",
        )
        
        assert item.package_name == "malicious-package"
        assert item.reason == "Security vulnerability"
    
    def test_blocklist_item_repr(self):
        """Метод __repr__"""
        item = BlocklistItem(package_name="malicious-package")
        expected = f"<BlocklistItem(id={item.id}, package={item.package_name})>"
        assert repr(item) == expected
    
    def test_blocklist_item_str(self):
        """Метод __str__"""
        item = BlocklistItem(package_name="malicious-package")
        assert str(item) == "malicious-package"


class TestAuditLogModel:
    """Тесты для модели AuditLog"""
    
    def test_create_audit_log(self):
        """Создание записи аудита"""
        log = AuditLog(
            action="login",
            user_id=uuid.uuid4(),
            ip_address="192.168.1.1",
            details={"username": "testuser"},
        )
        
        assert log.action == "login"
        assert log.ip_address == "192.168.1.1"
        assert log.details == {"username": "testuser"}
    
    def test_audit_log_repr(self):
        """Метод __repr__"""
        user_id = uuid.uuid4()
        log = AuditLog(action="login", user_id=user_id)
        expected = f"<AuditLog(id={log.id}, action={log.action}, user_id={user_id})>"
        assert repr(log) == expected
    
    def test_audit_log_str(self):
        """Метод __str__"""
        user_id = uuid.uuid4()
        log = AuditLog(action="login", user_id=user_id)
        assert str(log) == f"AuditLog: login by {user_id}"
    
    def test_audit_log_str_anonymous(self):
        """Метод __str__ для анонимного действия"""
        log = AuditLog(action="public_access")
        assert str(log) == "AuditLog: public_access by anonymous"
    
    def test_audit_log_create_factory(self):
        """Фабричный метод create"""
        user_id = uuid.uuid4()
        log = AuditLog.create(
            action="config_update",
            user_id=user_id,
            ip_address="10.0.0.1",
            details={"changed": "mirror.master"},
        )
        
        assert log.action == "config_update"
        assert log.user_id == user_id
        assert log.ip_address == "10.0.0.1"
        assert log.details == {"changed": "mirror.master"}
