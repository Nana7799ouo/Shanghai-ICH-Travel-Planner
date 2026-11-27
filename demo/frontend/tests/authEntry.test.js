import assert from 'node:assert/strict'
import {validateAuthForm,loginDestination,authErrorKey} from '../src/authEntry.js'
import {setLocale,t} from '../src/i18n.js'
const valid={username:'demo_user',password:'example-password',name:'Demo',phone:'10000000000',email:''}
assert.equal(validateAuthForm(valid,true),'')
assert.equal(validateAuthForm({...valid,password:''}),'请填写所有必填信息')
assert.equal(validateAuthForm({...valid,password:'short'},true),'请使用至少 8 位密码')
assert.equal(validateAuthForm({...valid,username:'ab'},true),'账号须为3至50位字母、数字、下划线、点或短横线')
assert.equal(validateAuthForm({...valid,phone:'bad-number'},true),'请输入有效的手机号')
assert.equal(validateAuthForm({...valid,name:'   '},true),'请填写所有必填信息')
assert.equal(validateAuthForm({...valid,name:'x'.repeat(101)},true),'名称不能超过100个字符')
assert.equal(validateAuthForm({...valid,email:'x'.repeat(255)},true),'邮箱不能超过254个字符')
assert.equal(validateAuthForm({...valid,email:'invalid'},true),'请输入有效的邮箱地址')
assert.equal(loginDestination('/planner?example=1'),'/planner?example=1')
assert.equal(loginDestination('/admin/users'),'/admin/users') // Authorization remains the router/backend's responsibility.
for(const path of ['https://example.com','//example.com','/\\example.com','/login','/?from=promo','/\n/planner']) assert.equal(loginDestination(path),'/venues')
assert.equal(authErrorKey('username: String should have at least 3 characters'),'登录或注册信息未通过校验，请核对后重试')
const key=validateAuthForm({...valid,password:''})
setLocale('en')
assert.equal(t(key),'Please complete all required fields.')
assert.equal(t('账号或密码错误'),'Incorrect username or password')
assert.equal(t('返回产品首页'),'Back to the home page')
setLocale('zh')
assert.equal(t(key),'请填写所有必填信息')
console.log('Auth entry checks passed: validation, local return targets and reactive bilingual error keys.')
