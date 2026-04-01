from broker.simplefx_client import get_client

def main():
    client = get_client()
    success = client.test_connection()
    
    if success:
        print("\n?? T?brikl?r! SimpleFX baglant?s? ugurla quruldu.")
        balance = client.get_balance()
        print(f"?? Cari Balans?n?z: {balance}")
    else:
        print("\n? Baglant? qura bilm?dik. Z?hm?t olmasa .env fayl?ndak? m?lumatlar? yoxlay?n.")

if __name__ == "__main__":
    main()
