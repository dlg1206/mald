import {OverlayTrigger, Tooltip} from "react-bootstrap";

const isAirGapped = import.meta.env.VITE_DISABLE_FORM === 'true';

const AirGapStatus = () => {
    return (
        <OverlayTrigger
            placement="left"
            overlay={
                <Tooltip id="airgap-tooltip">
                    {isAirGapped
                        ? 'Model loader service is not connected to the internet'
                        : 'Model loader service IS connected to the internet\n' +
                        'While no files will be installed on the host machine, network calls can still be made during serialization'}
                </Tooltip>
            }
        >
            <h5 style={{cursor: 'pointer'}}>
                {isAirGapped ? '🔒 Running in airgap mode' : '⚠️ Airgap mode not enabled'}
            </h5>
        </OverlayTrigger>
    )
}


export default AirGapStatus;

