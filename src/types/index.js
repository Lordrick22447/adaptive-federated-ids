/**
 * @typedef {Object} DashboardStats
 * @property {number} connectedClients
 * @property {number} communicationRound
 * @property {number} globalAccuracy
 * @property {number} globalF1
 * @property {number} detectedAttacks
 */

/**
 * @typedef {Object} Client
 * @property {string} id
 * @property {string} name
 * @property {'online'|'offline'} status
 * @property {string} dataProfile
 * @property {number} localSamples
 * @property {string} modelStatus
 * @property {string} lastUpdate
 * @property {number} localAccuracy
 * @property {number} localPrecision
 * @property {number} localRecall
 * @property {number} localF1
 */

/**
 * @typedef {Object} ClientDetails
 * @property {string} id
 * @property {string} name
 * @property {number} samples
 * @property {number} benignPercent
 * @property {number} attackPercent
 * @property {string} dominantAttackType
 * @property {number} localAccuracy
 * @property {number} localPrecision
 * @property {number} localRecall
 * @property {number} localF1
 * @property {Array<{label: string, count: number}>} classDistribution
 */

/**
 * @typedef {Object} PerformanceRound
 * @property {number} round
 * @property {number} accuracy
 * @property {number} precision
 * @property {number} recall
 * @property {number} f1
 */

/**
 * @typedef {Object} GlobalModelStats
 * @property {'Training'|'Ready'} status
 * @property {string} architecture
 * @property {number} currentRound
 * @property {number} trainingLoss
 * @property {number} validationLoss
 * @property {number} accuracy
 * @property {number} precision
 * @property {number} recall
 * @property {number} f1
 * @property {number} rocAuc
 * @property {Array<{round: number, trainingLoss: number, validationLoss: number}>} convergence
 * @property {Array<{method: string, accuracy: number, f1: number}>} comparison
 */

/**
 * @typedef {Object} DatasetStats
 * @property {string} name
 * @property {string} source
 * @property {number} featureCount
 * @property {string[]} csvSources
 * @property {number} totalRecords
 * @property {number} numClasses
 * @property {number} benignRecords
 * @property {number} attackRecords
 * @property {string} mostFrequentAttack
 * @property {string} leastFrequentAttack
 * @property {Array<{label: string, count: number}>} classDistribution
 */

/**
 * @typedef {Object} ExperimentResult
 * @property {string} method
 * @property {number} accuracy
 * @property {number} precision
 * @property {number} recall
 * @property {number} f1
 * @property {number} rocAuc
 * @property {number} trainingTime
 * @property {number} communicationRounds
 */

/**
 * @typedef {Object} PredictResponse
 * @property {string} prediction
 * @property {number} confidence
 * @property {string} model_version
 * @property {string} [attackCategory]
 * @property {boolean} demoMode
 */

/**
 * @typedef {Object} TrafficFeatures
 * @property {number} destinationPort
 * @property {number} flowDuration
 * @property {number} totalForwardPackets
 * @property {number} totalBackwardPackets
 * @property {number} flowBytesPerSec
 * @property {number} flowPacketsPerSec
 * @property {number} packetLengthMean
 * @property {number} packetLengthStd
 * @property {number} forwardPacketLengthMean
 * @property {number} backwardPacketLengthMean
 * @property {number} flowIATMean
 * @property {number} flowIATStd
 */

export {};
