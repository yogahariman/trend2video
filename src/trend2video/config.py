from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    openrouter_api_key: str = ""
    openrouter_discovery_model: str = ""
    openrouter_script_model: str = ""
    openrouter_vision_model: str = ""
    youtube_api_key: str = ""
    youtube_trend_query: str = "affiliate products"
    youtube_region_code: str = "ID"
    youtube_max_results: int = 25
    google_trends_geo: str = "ID"
    google_trends_max_results: int = 25
    google_trends_feed_url: str = "https://trends.google.com/trending/rss"
    trend_categories: str = "rumah tangga,dapur,elektronik,gadget,komputer,fashion,kecantikan,kesehatan,fitness,ibu dan anak,otomotif,hobi,hewan peliharaan,makanan dan minuman,perjalanan,perlengkapan kantor"
    tiktok_api_key: str = ""
    shopee_api_key: str = ""
    shopee_affiliate_id: str = ""
    tiktok_affiliate_id: str = ""
    heygen_api_key: str = ""
    runway_api_key: str = ""
    pika_api_key: str = ""
    google_cloud_project: str = ""
    google_application_credentials: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    database_url: str = "sqlite:///data/trend2video.db"
    output_dir: str = "outputs"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
