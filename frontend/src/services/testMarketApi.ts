import { getGoldSpot, getGoldCandles } from "./marketApi";

async function testMarketAPI() {
  try {
    const spot = await getGoldSpot();
    console.log("GOLD SPOT:", spot);

    const candles = await getGoldCandles(60, 24);
    console.log("GOLD CANDLES:", candles);
  } catch (error) {
    console.error("Market API error:", error);
  }
}

testMarketAPI();