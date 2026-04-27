CREATE DATABASE IF NOT EXISTS  bd_listing;
CREATE USER 'etl_user'@'localhost' IDENTIFIED BY 'Egp@fCDIeltadmin26';
GRANT ALL PRIVILEGES ON openmrs.* TO 'etl_user'@'localhost';
GRANT ALL PRIVILEGES ON bd_listing.* TO 'etl_user'@'localhost';
FLUSH PRIVILEGES;