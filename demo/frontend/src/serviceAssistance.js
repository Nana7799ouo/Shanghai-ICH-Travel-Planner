export const requestKinds = {booking:'预约协助',information:'信息查询'}
export const verificationLabels = {verified:'已核实',partial:'部分核实',unverified:'未核实'}
export const operatorLabels = {self:'用户自行预约',hotel:'酒店可代办',not_required:'无需预约',unknown:'待确认'}
export const channelLabels = {online:'线上',onsite:'线下',both:'线上或线下',unknown:'待确认'}
export const newStaffResult = () => ({
 verification:'unverified',booked_by:'unknown',channel:'unknown',price:'',activity_time:'',entry_exit:'',notes:'',
})
