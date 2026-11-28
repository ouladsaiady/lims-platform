import { useEffect, useRef } from 'react';
import JsBarcode from 'jsbarcode';

function SampleBarcode({ sampleNumber }) {
  const barcodeRef = useRef(null);

  useEffect(() => {
    if (!barcodeRef.current || !sampleNumber) return;

    JsBarcode(barcodeRef.current, sampleNumber, {
      format: 'CODE128',
      width: 2,
      height: 55,
      displayValue: true,
      fontSize: 14,
      margin: 8,
    });
  }, [sampleNumber]);

  return <svg ref={barcodeRef} aria-label={`Barcode for ${sampleNumber}`} />;
}

export default SampleBarcode;
