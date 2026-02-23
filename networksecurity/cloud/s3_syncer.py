import os

class S3Sync:
    def sync_folder_to_s3(self, local_folder: str, bucket_name: str, s3_folder: str):
        command = f"aws s3 sync \"{local_folder}\" s3://{bucket_name}/{s3_folder}"
        os.system(command)

    def sync_folder_from_s3(self, bucket_name: str, s3_folder: str, local_folder: str):
        command = f"aws s3 sync s3://{bucket_name}/{s3_folder} \"{local_folder}\""
        os.system(command)