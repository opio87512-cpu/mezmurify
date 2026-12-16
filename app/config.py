from pydantic_settings import BaseSettings,SettingsConfigDict

class Settings(BaseSettings):
    app_env:str="development"
    bot_token:str=""
    webhook_url:str=""
    webhook_secret:str=""
    database_url:str="sqlite:///./mezmurify.db"
    admin_ids:str=""
    admin_dashboard_password:str=""
    s3_endpoint:str=""
    s3_bucket:str=""
    s3_access_key:str=""
    s3_secret_key:str=""
    s3_region:str="auto"
    s3_public_url:str=""
    port:int=10000
    model_config=SettingsConfigDict(env_file=".env",extra="ignore")
    @property
    def admins(self):
        return {int(x.strip()) for x in self.admin_ids.split(",") if x.strip().isdigit()}
    @property
    def db_url(self):
        url=self.database_url
        if url.startswith("postgres://"):
            return url.replace("postgres://","postgresql+psycopg://",1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://","postgresql+psycopg://",1)
        return url
settings=Settings()
