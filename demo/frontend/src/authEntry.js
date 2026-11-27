// Keep canonical message keys so visible errors react to language changes.
export function validateAuthForm(form,register=false) {
  if(!form.username||!form.password||(register&&(!form.name?.trim()||!form.phone))) return '请填写所有必填信息'
  if(form.username.length>50||(register&&!/^[a-zA-Z0-9_.-]{3,50}$/.test(form.username))) return '账号须为3至50位字母、数字、下划线、点或短横线'
  if(form.password.length>128) return '密码不能超过128个字符'
  if(register) {
    if(form.password.length<8) return '请使用至少 8 位密码'
    if(form.name.trim().length>100) return '名称不能超过100个字符'
    if(!/^\+?[0-9][0-9 -]{5,23}$/.test(form.phone)) return '请输入有效的手机号'
    if(form.email?.trim().length>254) return '邮箱不能超过254个字符'
    if(form.email&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) return '请输入有效的邮箱地址'
  }
  return ''
}
export function loginDestination(raw) {
  const target=typeof raw==='string'?raw:'/venues'
  if(!target.startsWith('/')||target.startsWith('//')||/[\\\u0000-\u0020]/.test(target)) return '/venues'
  const pathname=target.split(/[?#]/)[0]
  return ['/','/login'].includes(pathname)?'/venues':target
}
export function authErrorKey(message) {
  // FastAPI's field-validation internals aren't useful public-facing copy.
  if(/^(username|password|name|phone|email):/.test(message)) return '登录或注册信息未通过校验，请核对后重试'
  return message
}
