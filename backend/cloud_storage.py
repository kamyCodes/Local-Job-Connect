"""Cloudinary-backed storage for resumes and company logos.

Uploads are never written to the local filesystem, which keeps the app working on
read-only serverless filesystems. Configuration comes from the CLOUDINARY_* env
variables; when they are missing, uploads fail with a friendly StorageError instead
of breaking the application.
"""

import os
import re
import time
from urllib.parse import urlparse

from werkzeug.utils import secure_filename

try:
    import cloudinary
    import cloudinary.uploader
except ImportError:  # pragma: no cover - keeps boot working if the package is absent
    cloudinary = None

RESUME_FOLDER = 'resumes'
LOGO_FOLDER = 'logos'
MAX_UPLOAD_BYTES = 4 * 1024 * 1024

ALLOWED_RESUME_EXTENSIONS = {'pdf', 'docx'}
ALLOWED_LOGO_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'svg'}

STORAGE_UNAVAILABLE = (
    'File storage is not configured. Please try again later.'
)
FILE_TOO_LARGE = 'File is too large. The maximum size is 4 MB.'


class StorageError(Exception):
    """Raised when a file cannot be stored; the message is safe to show to users."""


def is_configured():
    return all(
        os.getenv(name)
        for name in ('CLOUDINARY_CLOUD_NAME', 'CLOUDINARY_API_KEY', 'CLOUDINARY_API_SECRET')
    )


def init_cloudinary():
    """Configure the Cloudinary SDK once per process. Returns True when ready."""
    if cloudinary is None or not is_configured():
        return False

    cloudinary.config(
        cloud_name=os.getenv('CLOUDINARY_CLOUD_NAME'),
        api_key=os.getenv('CLOUDINARY_API_KEY'),
        api_secret=os.getenv('CLOUDINARY_API_SECRET'),
        secure=True,
    )
    return True


def file_extension(filename):
    return os.path.splitext(filename or '')[1].lower().lstrip('.')


def file_size(file_storage):
    """Return the size in bytes without consuming the upload stream."""
    stream = file_storage.stream
    position = stream.tell()
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(position)
    return size


def _upload(file_storage, folder, public_id_prefix, allowed_extensions, resource_type, invalid_message):
    if cloudinary is None or not is_configured():
        raise StorageError(STORAGE_UNAVAILABLE)

    original_filename = secure_filename(file_storage.filename or '')
    extension = file_extension(original_filename)
    if extension not in allowed_extensions:
        raise StorageError(invalid_message)

    if file_size(file_storage) > MAX_UPLOAD_BYTES:
        raise StorageError(FILE_TOO_LARGE)

    stem = os.path.splitext(original_filename)[0][:60].strip('_') or 'file'
    public_id = f'{folder}/{public_id_prefix}_{int(time.time())}_{stem}'
    if resource_type == 'raw':
        # Raw assets keep their extension in the public id so downloads resolve.
        public_id = f'{public_id}.{extension}'

    file_storage.stream.seek(0)

    try:
        result = cloudinary.uploader.upload(
            file_storage.stream,
            public_id=public_id,
            resource_type=resource_type,
            overwrite=False,
        )
    except Exception:
        raise StorageError('We could not upload your file right now. Please try again.')

    secure_url = result.get('secure_url')
    if not secure_url:
        raise StorageError('We could not upload your file right now. Please try again.')
    return secure_url


def upload_resume(file_storage, user_id):
    """Upload a resume and return its Cloudinary secure_url."""
    return _upload(
        file_storage,
        folder=RESUME_FOLDER,
        public_id_prefix=f'user{user_id}',
        allowed_extensions=ALLOWED_RESUME_EXTENSIONS,
        resource_type='raw',
        invalid_message='Only PDF and DOCX files are allowed!',
    )


def upload_logo(file_storage, prefix='logo'):
    """Upload a company logo and return its Cloudinary secure_url."""
    return _upload(
        file_storage,
        folder=LOGO_FOLDER,
        public_id_prefix=prefix,
        allowed_extensions=ALLOWED_LOGO_EXTENSIONS,
        resource_type='image',
        invalid_message='Invalid logo format. Allowed: PNG, JPG, JPEG, GIF, SVG.',
    )


def public_id_from_url(url, resource_type):
    """Recover the Cloudinary public id from a delivery URL."""
    path = urlparse(url).path
    marker = f'/{resource_type}/upload/'
    if marker in path:
        path = path.split(marker, 1)[1]
    elif '/upload/' in path:
        path = path.split('/upload/', 1)[1]
    else:
        path = path.lstrip('/')

    segments = path.split('/')
    if segments and re.fullmatch(r'v\d+', segments[0]):
        segments = segments[1:]

    public_id = '/'.join(segments)
    if resource_type == 'image':
        # Image public ids exclude the file extension.
        head, _, tail = public_id.rpartition('/')
        stem = tail.rsplit('.', 1)[0]
        public_id = f'{head}/{stem}' if head else stem
    return public_id


def delete_file(url_or_name, resource_type='raw'):
    """Delete a stored file. Returns True when the asset was removed."""
    if not url_or_name:
        return False

    # Legacy rows hold a bare local filename; nothing is stored in the cloud for them.
    if not str(url_or_name).startswith(('http://', 'https://')):
        return False

    if cloudinary is None or not is_configured():
        return False

    public_id = public_id_from_url(url_or_name, resource_type)
    if not public_id:
        return False

    try:
        result = cloudinary.uploader.destroy(public_id, resource_type=resource_type, invalidate=True)
    except Exception:
        return False

    return result.get('result') in ('ok', 'not found')
