import pandas as pd
import random
from datetime import datetime, timedelta

# Read the CSV
csv_path = r"C:\Users\ffarh\OneDrive\Desktop\Google_ADK\app_04\project_data\orders_1000.csv"
df = pd.read_csv(csv_path)

# Add delivery_date column
df['delivery_date'] = ''

# For each delivered order, add a delivery date (3-6 days after order_date)
for idx, row in df.iterrows():
    if row['status'] == 'Delivered':
        order_date_str = row['order_date']

        # Parse the date (format: M/D/YYYY or MM/DD/YYYY)
        try:
            order_date = datetime.strptime(order_date_str, '%m/%d/%Y')
        except ValueError:
            try:
                # Try without leading zeros
                parts = order_date_str.split('/')
                month, day, year = int(parts[0]), int(parts[1]), int(parts[2])
                order_date = datetime(year, month, day)
            except:
                print(f"Could not parse date: {order_date_str}")
                continue

        # Add random 3-6 days for delivery
        delivery_days = random.randint(3, 6)
        delivery_date = order_date + timedelta(days=delivery_days)

        # Format back to M/D/YYYY (Windows compatible)
        df.at[idx, 'delivery_date'] = f"{delivery_date.month}/{delivery_date.day}/{delivery_date.year}"

# Save the updated CSV with backup
import os
backup_path = csv_path.replace('.csv', '_backup.csv')
try:
    # Create backup
    if os.path.exists(csv_path):
        import shutil
        shutil.copy2(csv_path, backup_path)
        print(f"[OK] Created backup at {backup_path}")

    # Try to save
    df.to_csv(csv_path, index=False)
    print(f"[OK] Added delivery_date column to {csv_path}")
    print(f"[OK] Updated {len(df[df['status'] == 'Delivered'])} delivered orders")
except PermissionError:
    # Save to a new file instead
    new_path = csv_path.replace('.csv', '_updated.csv')
    df.to_csv(new_path, index=False)
    print(f"[WARNING] Could not overwrite original file (may be open in another program)")
    print(f"[OK] Saved updated data to: {new_path}")
    print(f"[OK] Updated {len(df[df['status'] == 'Delivered'])} delivered orders")
    print(f"\nPlease close any programs using the CSV and rename {os.path.basename(new_path)} to orders_1000.csv")

# Show sample of delivered orders
print("\nSample of delivered orders:")
print(df[df['status'] == 'Delivered'][['id', 'order_date', 'delivery_date', 'status']].head(10))
