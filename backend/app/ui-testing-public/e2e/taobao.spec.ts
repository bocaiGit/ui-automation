import {test} from './fixture';




const name = '17131151157'
const password = '121474129Nm@'




test.beforeEach(async ({ page }) => {
    page.setViewportSize({ width: 1400, height: 800 });
    // 设置页面视口大小为1280x768，模拟桌面浏览器窗口大小。
    // 注意页面的大小如果太小，可能会导致元素定位失败。
    // 因为窗口变小会导致大模型解析不到某些元素， 就会导致测试失败。
    await page.goto('https://seller.sviptrader.com/home/index');
    // 具体打开的页面链接， 等待页面加载完成。
    await page.waitForLoadState('networkidle');
    // 等待网络空闲，确保所有资源加载完成。
});


// @ts-ignore
test('sample_order_send', async ({
  ai,
  // 所有控件都可以使用大模型进行操作。如： await agent.ai(功能描述);
  aiQuery,
  // 获取数据存储到变量， 如： const items = await aiQuery<Array<{ title: string; price: number }>>('获取搜索结果中的商品标题和价格',);
  aiAssert,
  // 断言操作，用于验证页面上的元素是否符合预期。如：  await aiAssert('界面左侧有类目筛选功能');    断言左侧有类目筛选功能
  aiInput,
  // 输入操作，用于在文本框或输入框中输入文本。如： await aiInput('在搜索框中输入 "headphone"');    在搜索框中输入 "headphone"
  aiTap,
  // 点击操作，用于模拟用户点击页面上的元素。如： await aiTap('点击搜索按钮');    点击搜索按钮
  aiScroll,
  // 滚动操作，用于模拟用户滚动页面。如： await aiScroll('滚动到搜索结果的底部');    滚动到搜索结果的底部
  aiWaitFor,
  // 等待操作，用于等待页面上的元素出现或满足特定条件。如： await aiWaitFor('搜索结果加载完成');    等待搜索结果加载完成
  aiRightClick,
  // 右键点击操作，用于模拟用户右键点击页面上的元素。如： await aiRightClick('右键点击商品图片');    右键点击商品图片
  //  recordToReport,
  // 记录操作到测试报告，用于在测试失败时生成详细的错误信息。如： await recordToReport('搜索结果', { content: '耳机搜索的最终结果' });  使用 recordToReport 记录当前状态

}) => {
    await ai('点击登录框的‘密码登录’文字选项卡，确保切换到密码输入模式。' );
    console.log('切换到密码登录模式');
    await ai('在手机图标右侧的输入框内输入: '+ name);
    console.log('输入账号：'+ name);
    await ai('在锁形图标右侧的输入框内输入: password123');
    console.log('输入密码：'+ password);
    await ai('点击登录按钮');
    console.log('点击登录按钮');
    await ai('在包含‘菠菜测试公司1206’的卡片（或列表项）中，点击‘进入团队’按钮。')
    await aiAssert('登录成功');
    console.log('登录成功');
    await ai('点击页面上方的样品tab，切换到样品订单页面');
    console.log('点击页面上方的样品tab，切换到样品订单页面');   
    await aiAssert('样品订单页面显示正常');

})
