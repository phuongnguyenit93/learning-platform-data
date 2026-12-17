# Kiểm chứng credit memo, debit memo, cancellation và chuỗi tham chiếu

## 1. Mục tiêu và phạm vi

Một invoice có thể có nhiều chứng từ điều chỉnh về sau: credit memo giảm tiền phải thu, debit memo tăng tiền phải thu, cancellation vô hiệu hóa một billing đã tạo, rồi một invoice thay thế được lập lại. Nếu chỉ xem số tiền cuối hoặc một trạng thái Completed, người kiểm tra có thể bỏ sót điều chỉnh trùng, memo chưa chuyển FI hoặc một cancellation chưa được đối chiếu đầy đủ.

Bài học thuộc SAP_FUNCTIONAL, tập trung vào đối chiếu dữ liệu chủ, chứng từ SD và bút toán FI để xác định sai lệch trong chuỗi billing. Sau bài, người học có thể:

- Phân biệt credit/debit memo request với credit/debit memo thực sự.
- Chọn đúng phạm vi kiểm chứng cho điều chỉnh một phần và cancellation.
- Truy vết quan hệ header/item giữa invoice gốc, request, memo, cancellation và rebilling.
- Tính tác động thuần mà không cộng trùng request hoặc bỏ mất bút toán đối ứng.
- Kiểm tra account, amount, currency, ngày, thuế, trạng thái posting và clearing.
- Nhận diện điều chỉnh trùng, tham chiếu sai, thiếu mắt xích và kết quả chưa được chứng minh.

**Các mã và số liệu trong bài là giả định độc lập. Chưa có thao tác tạo, hủy, posting, clearing hoặc hoàn tiền nào được thực hiện trên hệ thống SAP.** Những mã bắt đầu B07 chỉ là nhãn học tập, không phải số chứng từ SAP để tra cứu.

Phạm vi chính là SD Billing chuyển sang FI-AR thông thường. Các tình huống không tự áp dụng cho FI-CA, payment card, intercompany, down payment, revenue recognition nâng cao hoặc quy trình thuế điện tử địa phương. Khi các phạm vi này xuất hiện, cần đọc thêm thiết kế đúng sản phẩm và phiên bản.

Tên app, transaction và hành vi tự động có thể khác theo edition, release và cấu hình. Trong bài, các ví dụ F2, G2, L2 hoặc S1 nếu được nhắc là mã thường gặp trong tài liệu SAP, không phải bằng chứng rằng hệ thống thực tế đang dùng các mã đó. Quyết định kiểm chứng phải dựa trên document type/category và thiết lập đang hoạt động.

## 2. Phân biệt mục đích và đối tượng

### 2.1. Request, billing document và journal entry

| Đối tượng | Vai trò trong phạm vi bài | Bằng chứng chưa được suy ra |
|---|---|---|
| Credit memo request | Sales document đề nghị giảm cho khách; có thể cần kiểm tra/phê duyệt | Chưa tự chứng minh FI đã giảm phải thu |
| Debit memo request | Sales document đề nghị tính thêm cho khách | Chưa tự chứng minh đã lập debit memo hoặc tăng AR |
| Credit memo | Billing document giảm khoản phải thu khi được xử lý kế toán phù hợp | Chưa tự chứng minh khách đã được hoàn tiền mặt/ngân hàng |
| Debit memo | Billing document tăng khoản phải thu khi được xử lý kế toán phù hợp | Chưa tự chứng minh khách đã thanh toán khoản thêm |
| Cancellation billing document | Chứng từ hủy gắn với billing bị hủy | Chưa tự chứng minh đã đảo PGI hoặc hàng đã về kho |
| Journal entry | Bằng chứng hạch toán FI của giao dịch liên quan | Chưa tự chứng minh khoản phải thu đã được clearing |
| Payment/refund/clearing | Tác động thanh toán và đối trừ công nợ | Không thay thế việc kiểm tra memo hoặc cancellation trong SD |

SAP định nghĩa credit memo và debit memo là billing document, có thể tham chiếu request tương ứng hoặc invoice. Credit memo giảm phải thu, debit memo tăng phải thu. Vì vậy, phải tách bước tạo request khỏi bước billing và kiểm tra FI thực tế. [SAP Help – Credit Memo and Debit Memo](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/1670b6535fe6b74ce10000000a174cb4.html)

Một request đã Approved hoặc đã gỡ billing block vẫn chưa đủ để ghi “đã credit khách”. Cần tìm memo thực sự, item được billed, trạng thái chuyển FI và dòng khách hàng liên quan.

### 2.2. Chọn đường xử lý theo vấn đề cần giải quyết

Bảng là khung phân tích nghiệp vụ; thao tác cụ thể vẫn theo quy trình được duyệt.

| Vấn đề | Hướng cần xem xét | Điều cần kiểm chứng |
|---|---|---|
| Invoice vẫn giữ hiệu lực nhưng khách được giảm một khoản | Credit memo theo quy trình | Chỉ giảm đúng phần được duyệt, không hủy invoice gốc một cách ngầm định |
| Invoice thiếu khoản cần thu thêm | Debit memo theo quy trình | Khoản tăng đúng lý do, amount, reference và account |
| Billing sai cần được vô hiệu hóa rồi lập lại | Cancellation và rebilling nếu được phép | Hủy đúng billing, có đối ứng FI khi cần, nguồn mở lại đúng phạm vi |
| Chỉ request chưa billing bị từ chối | Reject/đóng request theo quy trình | Không nhầm với cancellation billing hoặc FI reversal |
| Hàng thật sự trả về | Quy trình returns và chứng từ kho tương ứng | Credit memo không tự làm tăng tồn |
| Khách đã trả tiền rồi được giảm | Credit memo và xử lý AR/refund phù hợp | Tiền đã thu, clearing và khoản phải trả lại được kiểm tra riêng |

Không chọn giữa credit memo và cancellation chỉ dựa trên việc “cả hai đều làm giảm số tiền”. Một credit memo có thể giữ invoice gốc và bổ sung một điều chỉnh; cancellation có quan hệ hủy rõ ràng với billing gốc và có thể mở nguồn cho lập lại.

### 2.3. Invoice correction request là đối tượng riêng

Invoice correction request dùng để sửa quantity hoặc price của item invoice theo cấu trúc credit item và debit item. Phần chênh lệch hình thành từ giá trị gốc và giá trị đã sửa; không được cộng toàn bộ hai vế như hai lần điều chỉnh độc lập. SAP mô tả đối tượng này tham chiếu invoice và có các cặp item được tạo cho item nguồn. [SAP Help – Invoice Correction Request: Definition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/a165b65334e6b54ce10000000a174cb4.html?q=Returns+and+CBAR+Process+)

Trong báo cáo, giữ phân loại này riêng khỏi một request nhập một khoản delta đơn giản. Cách biểu diễn dấu và loại billing sau correction request phụ thuộc thiết kế; đọc quantity, condition, item category và FI thay vì suy từ một dấu trừ ở header.

## 3. Chuỗi tham chiếu cần được kiểm chứng ở cấp item

### 3.1. Các luồng thường gặp

~~~text
Luồng giảm một phần:
Invoice gốc → Credit memo request → Credit memo → Journal entry
      └───────────────────────────────────────────────┘
                 Quan hệ cần truy về giao dịch gốc

Luồng thu thêm:
Invoice gốc → Debit memo request → Debit memo → Journal entry

Luồng tạo memo trực tiếp trong phạm vi hỗ trợ:
Invoice gốc → Credit/debit memo → Journal entry

Luồng hủy và lập lại:
Nguồn billable → Invoice cũ → Cancellation billing → FI đối ứng nếu cần
       └──────→ Invoice thay thế → Journal entry mới
~~~

Các mũi tên là quan hệ nghiệp vụ cần kiểm tra, không khẳng định mọi màn hình sẽ vẽ cùng một đồ thị. Luồng memo trực tiếp không có request không tự là lỗi nếu đúng quy trình và cấu hình.

SAP liệt kê invoice, credit/debit memo và cancellation có các loại reference document tương ứng. Billing có thể dựa trên toàn bộ chứng từ, một số item hoặc quantity trong phạm vi hỗ trợ. Vì vậy, không chỉ nối số header rồi bỏ qua item nguồn. [SAP Help – Reference Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/df6fb6535fe6b74ce10000000a174cb4.html)

### 3.2. Ba loại “reference” cần tách

| Loại liên kết | Dùng để làm gì? | Rủi ro nếu dùng một mình |
|---|---|---|
| Quan hệ chứng từ SD và item nguồn | Truy giao dịch, quantity và chuỗi billing | Có thể chưa đủ chi tiết FI/clearing |
| Reference/assignment trong FI | Hỗ trợ nhóm và tra cứu giao dịch | Một chuỗi text giống nhau chưa chứng minh đúng item nguồn |
| Số invoice ghi trong note, email hoặc output | Hỗ trợ đọc hồ sơ | Có thể gõ sai, không có quan hệ hệ thống hoặc không kiểm soát |

Trong thiết kế FI, reference number và assignment number có thể được chuyển từ SD theo cấu hình để liên kết các chứng từ thuộc một giao dịch. Cần kiểm tra quy tắc nguồn của từng trường; không mặc định chúng luôn bằng số invoice gốc. [SAP Help – Forwarding Billing Data to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9da51938e0a54f708ebda0b1f44aff05/9c70b6535fe6b74ce10000000a174cb4.html)

Một credit memo ghi “INV-123” trong text nhưng hệ thống tham chiếu item của INV-456 là ngoại lệ cần xử lý. Một dòng FI có reference đúng cũng chưa chứng minh quantity hay material của memo đúng.

### 3.3. Khóa hồ sơ tối thiểu

Để một người khác kiểm tra lại được, nên giữ:

- System/client, company code, sales organization và environment.
- Billing number/type/category, item, predecessor và predecessor item.
- Invoice gốc được điều chỉnh, chuỗi request nếu có và chứng từ hủy nếu có.
- Payer, sold-to, material và lý do điều chỉnh.
- Quantity/UoM, base amount, delta, tax, gross và currency.
- Billing date, posting date, service rendered date khi liên quan và cutoff báo cáo.
- Journal entry number, company code, fiscal year và các dòng FI cần đối chiếu.
- Clearing document/date và payment/refund nếu thuộc phạm vi.
- Approval, block, rejection, cancellation/posting status và bằng chứng đọc lại.

Đây là khung evidence của bài học, không phải danh sách trường bắt buộc nằm trong một app duy nhất. Không suy số journal entry từ số billing chỉ vì hai số tình cờ giống nhau; sử dụng liên kết chứng từ hoặc khóa kế toán đầy đủ.

### 3.4. Process flow rút gọn không phải mọi mắt xích

SAP phân biệt process flow trong công cụ billing, vốn tập trung theo vai trò, với document flow rộng hơn trong các ứng dụng Display/Change Billing Documents. Một chứng từ không thấy trên sơ đồ hiện tại chưa đủ chứng minh nó không tồn tại. [SAP Help – Manage Billing Documents, phần Process Flow](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d2185b549a8c8e4ce10000000a4450e5.html)

Khi thiếu mắt xích, tìm trực tiếp theo số, kiểm tra filter, quyền và trạng thái. Nếu vẫn chưa thấy, báo “chưa xác minh được” kèm giới hạn truy cập; không tự dựng chuỗi chỉ từ mô tả trong email.

## 4. Kiểm chứng request trước khi kiểm tra memo

### 4.1. Request có đúng phạm vi được duyệt không?

Với request có tham chiếu invoice, đối chiếu:

1. Invoice/item nguồn có đúng giao dịch bị điều chỉnh không?
2. Payer và company code có đúng không?
3. Lý do là price, quantity, quality, phí bổ sung hay vấn đề khác?
4. Quantity và amount trong request thể hiện toàn bộ giao dịch hay chỉ phần cần điều chỉnh?
5. Có những request/memo khác đã xử lý cùng lý do và cùng phần giá trị không?
6. Phê duyệt, billing block và rejection đang ở trạng thái nào?
7. Có item bị từ chối hoặc chưa đủ dữ liệu nhưng header nhìn như hoàn tất không?

Không tự lấy quantity đã trả hàng để tính price credit nếu yêu cầu chỉ giảm giá và không có trả hàng vật lý. Mỗi lý do có quantity và cơ sở tính riêng.

### 4.2. Approval, block và rejection là các trục khác nhau

Một request có thể được tạo nhưng còn blocked; có thể approved nhưng chưa billed; có thể bị reject; hoặc chỉ một số item được xử lý. Không dùng “saved” thay cho “approved”, cũng không dùng “approved” thay cho “posted”.

Trong ứng dụng Manage Credit Memo Requests – Version 2, SAP cho phép theo dõi status và block; nếu request relevant for approval, workflow được kích hoạt khi lưu. Đây là hành vi có điều kiện theo phạm vi và cấu hình, không khẳng định mọi request đều đi qua cùng workflow. [SAP Help – Functional Details: Manage Credit Memo Requests – Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/983f360c88124424a029b0afa5b22c4d.html)

Manage Debit Memo Requests có chức năng quản lý billing block, rejection và xem process flow. Việc gỡ block là một bước xử lý request; vẫn phải kiểm tra debit memo và journal entry phía sau. [SAP Help – Manage Debit Memo Requests](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d361d2562f0b317be10000000a44147b.html)

### 4.3. Request không có reference trong phạm vi cho phép

Một số quy trình cho phép tạo request không có preceding document. Không tự kết luận tất cả trường hợp này không hợp lệ; phải kiểm tra document type và quy định. Tuy nhiên, nếu requirement của ca là điều chỉnh invoice cụ thể, cần đủ quan hệ và hồ sơ để chứng minh invoice đó.

Tài liệu ERP về tạo request nêu khả năng có hoặc không tham chiếu chứng từ trước. Tài liệu cũng lưu ý quantity đã được credit khi tiếp tục tạo request tham chiếu, nhưng không nên dùng thông báo hệ thống như bảo đảm chống trùng cho mọi trường hợp điều chỉnh giá trị. [SAP Help – Creating Credit and Debit Memo Requests, phạm vi SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/78e0627c34ef43879d72718e21ea517b/9e65b65334e6b54ce10000000a174cb4.html)

Báo cáo kiểm chứng vẫn phải tính lũy kế các điều chỉnh theo item và lý do. Hai request độc lập có thể cùng đề nghị một khoản giảm; việc có số request khác nhau không làm chúng trở thành hai khoản hợp lệ.

## 5. Kiểm chứng giá trị, dấu và dữ liệu được copy

### 5.1. Không dùng tên chứng từ để đoán dấu kỹ thuật

Credit memo thường được hiểu theo tác động giảm phải thu, debit memo theo tác động tăng phải thu. Tuy nhiên, màn hình, API hoặc báo cáo có thể hiển thị amount dương, amount âm, debit/credit indicator hoặc dấu theo category.

Trước khi tổng hợp, quy đổi về một quy ước quản trị rõ ràng:

~~~text
Tác động tăng nghĩa vụ khách phải trả: dấu +
Tác động giảm nghĩa vụ khách phải trả: dấu –
~~~

Dấu này là quy ước của báo cáo học tập, không phải yêu cầu sửa dấu trên SAP. Phải kiểm tra amount và debit/credit thực tế trong FI để xác nhận chiều.

Ví dụ trong một ca không thuế: invoice 10 triệu có tác động +10 triệu; credit memo 1 triệu có tác động −1 triệu; debit memo 0,3 triệu có tác động +0,3 triệu. Không tự nhân thêm −1 chỉ vì nguồn đã có amount âm và category là credit memo; đó có thể gây đổi dấu hai lần.

### 5.2. Quantity và amount không phải cùng một loại điều chỉnh

Một credit memo có quantity tham chiếu 20 EA có thể là giảm giá 20.000 VND/EA cho 20 EA đã bán, tổng 400.000 VND. Điều này không tự chứng minh khách trả lại 20 EA hoặc doanh nghiệp phải đảo PGI 20 EA.

Một debit memo có thể thu thêm một khoản phí theo amount mà không làm tăng lượng giao hàng. Do đó, báo cáo quantity thực giao và báo cáo lượng dùng làm cơ sở tính memo phải có tên riêng.

Kiểm tra từng item:

| Thành phần | Cần xác nhận |
|---|---|
| Quantity | Toàn bộ quantity nguồn hay phần bị ảnh hưởng? |
| UoM | EA, BOX, H hoặc đơn vị khác có nhất quán không? |
| Đơn giá và cơ sở | Theo 1 EA, 100 EA, phần trăm hay khoản cố định? |
| Condition | Active, manual, statistical hoặc có điều kiện đặc biệt? |
| Delta | Chỉ phần chênh lệch hay toàn giá trị thay thế? |
| Tax/gross | Net và gross có được phân biệt rõ không? |
| Đã điều chỉnh trước đó | Có trùng phần quantity/value/lý do không? |

Nếu giảm 5% của 20.000.000 VND, khoản giảm net là 1.000.000 VND. Nếu chỉ 4.000.000 VND của invoice thuộc phạm vi duyệt, không lấy cả 20.000.000 VND làm cơ sở để credit.

### 5.3. Copying control và pricing có thể làm memo khác request

Reference đúng không bảo đảm giá được giữ nguyên. Copying control quyết định dữ liệu được mang sang và pricing type có thể giữ hoặc xác định lại các price element.

SAP mô tả pricing type trong copying control cho billing, với các khả năng như pricing mới hoàn toàn, giữ manual condition và xác định lại phần còn lại, hoặc copy không đổi. Vì vậy, phải đọc condition thực tế trên billing memo, không chỉ kiểm tra amount request đã duyệt. [SAP Help – Pricing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/25de5f7eadc94d688aa3ce34de0cd09b/e86fb6535fe6b74ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002)

Khi amount thay đổi giữa request và memo, kiểm tra:

1. Có cùng item/quantity và phần còn lại cần bill không?
2. Pricing type có redetermine condition không?
3. Có thay đổi condition record, pricing date hoặc manual condition không?
4. Có thuế, tỷ giá, rounding hoặc phí khác không?
5. Có item bị reject hoặc bị loại khỏi billing không?
6. Có tạo nhiều memo từ một request hoặc gộp nhiều nguồn theo quy trình không?

Đừng sửa amount FI bằng tay chỉ để khớp request khi chưa biết nguyên nhân. Cần giữ nguồn của chênh lệch và xác nhận kết quả nào được duyệt.

### 5.4. Các loại ngày cần giữ riêng

| Trường/ngữ cảnh | Ý nghĩa kiểm tra |
|---|---|
| Ngày invoice gốc | Thời điểm billing gốc theo chứng từ |
| Ngày dịch vụ/cung ứng liên quan | Cơ sở thời gian nghiệp vụ khi điều chỉnh, nếu áp dụng |
| Ngày tạo request | Khi đề nghị được ghi nhận |
| Ngày phê duyệt | Khi được phép tiếp tục theo workflow |
| Billing date của memo/cancellation | Ngày của billing điều chỉnh/hủy |
| Posting date | Kỳ và ngày ghi FI |
| Clearing date | Khi khoản được clearing |
| Output/send time | Khi tài liệu được phát hành/gửi |
| Cutoff và extraction time | Ranh giới thông tin của báo cáo |

SAP lưu ý khi tạo credit/debit memo cần ngày dịch vụ liên quan để xác định thuế phù hợp với giao dịch trước đó trong phạm vi tài liệu. Khi thực hành, đối chiếu trường và thiết kế thuế cụ thể; không chọn ngày hiện tại chỉ vì đó là ngày người dùng đang thao tác. [SAP Help – Creating a Credit Memo / Debit Memo](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/f603b953495bb44ce10000000a174cb4.html)

Bài không đưa ra quy định pháp lý về ngày hóa đơn hoặc thuế của một quốc gia. Khi kiểm tra môi trường thật, các ngày phải đáp ứng quy tắc và quy trình đã được đơn vị có trách nhiệm xác nhận.

### 5.5. Currency, tax và rounding

Không cộng trực tiếp một invoice USD với credit memo VND rồi gọi là tổng điều chỉnh. Khi cần tổng hợp, giữ transaction currency và reporting currency riêng, cùng tỷ giá/ngày chuyển đổi và chênh lệch được giải thích.

Nếu invoice gốc có thuế, một khoản giảm net có thể đi kèm thuế điều chỉnh theo thiết kế. Đối chiếu net, tax và gross; không dùng số gross để so với quyền phê duyệt net mà không nêu quy tắc.

Khi có rounding, xác định cấp làm tròn là item hay header và ngưỡng được chấp nhận. Chênh lệch nhỏ vẫn cần giải thích; không chỉnh quantity hoặc tạo memo phụ chỉ để số học đẹp hơn.

## 6. Cancellation: vô hiệu hóa billing và kiểm tra đối ứng

### 6.1. Hủy không phải xóa dấu vết

Cancellation tạo chứng từ hủy có quan hệ với billing bị hủy. Billing gốc và lịch sử vẫn phải truy vết được; không xóa invoice khỏi hồ sơ rồi chỉ giữ invoice thay thế.

Trong phạm vi S/4HANA on-premise được SAP mô tả, cancellation copy dữ liệu từ billing gốc và cần đối ứng FI khi gốc đã posted; nguồn đã bill có thể mở lại cho billing đúng. SAP cũng nêu mapping billing type với cancellation type. [SAP Help – Canceling Billing Documents, phạm vi on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html)

Khi kiểm tra một lần hủy, cần biết đối tượng bị hủy là invoice, credit memo hay debit memo. Hủy credit memo có tác động ngược với hủy invoice. Không gán mọi cancellation một dấu âm cố định trong báo cáo.

### 6.2. Hai trường hợp posting phải phân biệt

| Tình trạng billing gốc | Điều phải kiểm tra |
|---|---|
| Chưa posted FI | Có thực sự chưa có journal entry? Cặp gốc/hủy được đánh dấu thế nào? |
| Đã posted FI | Có journal entry gốc và đối ứng hủy đúng không? Hạch toán tự động hay cần xử lý tiếp trong phạm vi đó? |

Tài liệu Manage Billing Documents – Version 2 cho Cloud Public Edition mô tả: nếu gốc đã posted, cancellation được post tự động để đối ứng; nếu gốc chưa posted, hai billing nhận posting status E và không cần journal entry. Đây là hành vi của phạm vi được dẫn; vẫn phải đọc kết quả thực tế và lỗi phát sinh. [SAP Help – Functional Details: Manage Billing Documents – Version 2, Posting Behavior for Cancellation Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html)

Không coi thiếu journal entry của cặp chưa posted là lỗi cần tạo bút toán thủ công. Ngược lại, với gốc đã posted, một dòng SD ghi Canceled chưa đủ để đóng hồ sơ nếu chưa đối chiếu kết quả FI theo quy trình của hệ thống.

### 6.3. Cancellation không tự thực hiện mọi tác động logistics

Hủy billing không tự chứng minh các việc sau:

- Hàng đã quay về kho.
- PGI đã được đảo.
- Delivery đã bị hủy.
- Carrier đã nhận yêu cầu dừng giao.
- Khách đã được hoàn tiền.
- Các memo khác liên quan đã tự bị hủy.
- Thuế/output ngoài hệ thống đã được xử lý hết.

Nếu mục tiêu bao gồm hàng trả về, hủy giao hoặc hoàn tiền, lập các công việc và bằng chứng riêng. Một cancellation có thể chỉ xử lý phần billing/FI trong chuỗi rộng hơn.

### 6.4. Hủy một phần và giới hạn công cụ

Không khẳng định mọi edition/app đều chỉ hủy toàn bộ hoặc đều cho hủy item. Một số phạm vi có chức năng item cancellation với các giới hạn. Trước khi thao tác, xác định khả năng của công cụ, trạng thái gốc và tác động tới item nguồn.

Trong bài, các ca cancellation đều giả định **hủy toàn bộ billing được chỉ định**, trừ khi đề nêu khác. Không suy một khoản hủy 2.000.000 VND từ invoice 10.000.000 VND là full cancellation nếu chưa biết phạm vi item.

Nếu cần sửa một phần giá trị mà invoice gốc vẫn có hiệu lực, cân nhắc đường memo theo quy trình; không cố ép cancellation một phần chỉ vì muốn tránh tạo request.

### 6.5. Rebilling cần kiểm tra lại nguồn và các điều chỉnh trước đó

Nguồn mở lại cho billing không có nghĩa được tạo invoice mới ngay mà bỏ qua các memo đã tồn tại. Trước rebilling:

1. Xác nhận item/quantity nguồn đã mở đúng mức và không tạo thêm nghĩa vụ ngoài giao dịch.
2. Liệt kê credit/debit memo còn hiệu lực, kể cả phát sinh trước cancellation.
3. Xác định invoice mới đã bao gồm điều chỉnh nào.
4. Quyết định xử lý từng memo cũ theo quy trình; không giả định cancellation invoice kéo theo hủy memo.
5. Đối chiếu chuỗi FI sau rebilling để tránh giảm hoặc tăng hai lần.

Ví dụ độc lập: invoice 12.000.000 VND có credit memo 600.000 VND. Sau đó invoice bị hủy toàn bộ và được lập lại 11.400.000 VND, nhưng credit memo 600.000 vẫn còn hiệu lực. Tác động thuần có thể là 10.800.000 VND trong giả định không có chứng từ khác, nghĩa là khoản giảm đã bị tính hai lần. Cần điều tra và xử lý chứng từ phù hợp; không chỉ sửa số tổng báo cáo.

## 7. FI, clearing và hoàn tiền là các lớp cần kiểm tra riêng

### 7.1. Bút toán minh họa trong ca đơn giản

Bảng dưới chỉ áp dụng ca invoice thông thường, không thuế, không accrual, không ngoại tệ và tài khoản đã được xác định đúng.

| Giao dịch | Dòng khách hàng | Dòng doanh thu/giảm trừ theo thiết kế |
|---|---|---|
| Invoice 10 triệu | Debit AR 10 triệu | Credit 10 triệu |
| Credit memo 1 triệu | Credit AR 1 triệu | Debit 1 triệu |
| Debit memo 0,3 triệu | Debit AR 0,3 triệu | Credit 0,3 triệu |
| Hủy invoice đã posted | Đối ứng tác động invoice | Đối ứng theo kết quả cancellation |
| Hủy credit memo đã posted | Đối ứng tác động credit memo | Đối ứng theo kết quả cancellation |

Journal entry thực tế có thể nhiều dòng do tài khoản thuế, giảm trừ, assignment hoặc cơ chế đặc biệt. Không bắt buộc số dòng hoặc tên tài khoản giống bảng.

Cần kiểm tra cả amount lẫn G/L. Một credit memo giảm AR đúng nhưng vào sai tài khoản giảm trừ vẫn là lỗi phân loại. Một debit memo có đúng reference nhưng currency/amount sai vẫn là lỗi.

### 7.2. Tổng công nợ thuần không phải trạng thái open item

Một invoice debit 10 triệu và credit memo credit 1 triệu cho tác động thuần 9 triệu trước thanh toán. Nhưng invoice có thể vẫn hiển thị open 10 triệu và credit memo là open credit 1 triệu nếu chưa clearing. Phép tính ròng không chứng minh hai item đã được đối trừ.

Báo cáo nên tách:

- Tác động billing/FI thuần của chuỗi.
- Tổng debit/credit open items trong phạm vi.
- Clearing đã thực hiện và quan hệ giữa các item.
- Payment hoặc refund thực tế.

Không gọi credit memo là “đã hoàn tiền” chỉ vì giảm phải thu. Nếu khách chưa trả tiền, nó có thể giảm số còn phải trả; nếu khách đã trả, có thể tạo số dư credit chờ đối trừ hoặc hoàn theo quyết định.

### 7.3. Khi chứng từ đã cleared

Nếu invoice hoặc journal entry đã cleared, đọc clearing document và các item liên quan trước khi hủy/đảo theo quy trình. Không tự reset clearing chỉ để thao tác khác chạy qua.

SAP có cơ chế Reset Cleared Items; thao tác reset và reset-and-reverse khác nhau về việc có đảo clearing entry hay không. Khi reset, các item có thể trở lại mở; việc chọn phương án phải dựa trên tình huống và tác động kế toán thực tế. [SAP Help – Resetting Clearing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/ab80d1538cdf4608e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2608.500)

Bài chỉ yêu cầu nhận diện và giao chủ AR/FI xử lý theo quyền; không đưa reset clearing vào danh sách thao tác mặc định cho mọi cancellation.

### 7.4. Không sửa riêng FI để giả lập kết quả SD

Một FI reversal thủ công không tự chứng minh billing SD đã bị cancellation và nguồn đã được mở lại đúng. Một cancellation SD cũng cần đối chiếu FI theo phạm vi của nó. Để hồ sơ nhất quán, phải xử lý từ đúng đối tượng và quy trình được duyệt, giữ quan hệ giữa hai phân hệ.

Sau timeout hoặc lỗi giao diện, đọc lại billing và journal entry đích trước retry. “Không thấy phản hồi” không đủ để tạo memo/cancellation lần nữa.

## 8. Tình huống A: giảm giá một phần rồi thu thêm phí

### 8.1. Dữ kiện và giả định độc lập

Ca này dùng nhãn B07-A. Không cộng với các ca sau.

| Thành phần | Dữ kiện |
|---|---|
| Order / delivery | B07-SO-A / B07-DEL-A |
| Invoice gốc | B07-INV-A, item 10 |
| Khách/payer | B07-PAY-A |
| Material | B07-MAT-A |
| Quantity đã giao và PGI | 100 EA |
| Đơn giá invoice | 200.000 VND/EA |
| Invoice net | 20.000.000 VND |
| Thuế, ngoại tệ, discount ban đầu | Không xét trong ca |
| Returns, đảo PGI, biến động tồn sau giao | Không có |
| Thanh toán/clearing | Chưa có |
| Giá trị được duyệt giảm | 20 EA trong số 100 EA giảm 20.000 VND/EA |
| Phí được duyệt thu thêm | 300.000 VND cho cùng giao dịch |

Quy trình giả định yêu cầu memo request, phê duyệt và gỡ billing block trước khi tạo billing memo. Không dùng invoice correction request trong ca này. Các giá trị copy sang memo đúng như được duyệt, không có rounding hay pricing khác.

G/L minh họa đã được FI phê duyệt:

- 510700: doanh thu hàng hóa trước giảm trừ.
- 519700: giảm trừ giá bán.
- 530700: doanh thu phụ phí tính cho khách.
- Dòng khách hàng dùng payer và reconciliation account theo thiết kế FI; không post tay vào tài khoản đối chiếu.

Các nhãn journal entry chỉ là mã học tập. Tất cả giờ theo Asia/Saigon, UTC+7.

### 8.2. Diễn biến chứng từ

| Thời điểm | Sự kiện | Kết quả giả định |
|---|---|---|
| 27/12/2026 09:00 | B07-INV-A được tạo | Billing 20.000.000 VND |
| 27/12 09:05 | INV-A posted | JE-A0: tăng AR 20.000.000 |
| 28/12 08:00 | Tạo B07-CR-A | Request giảm 400.000, tham chiếu INV-A/item 10; blocked |
| 28/12 09:00 | Người có quyền phê duyệt | Request được duyệt theo quy trình ca |
| 28/12 09:10 | Gỡ block đúng thẩm quyền | Đủ điều kiện tạo credit memo |
| 28/12 10:00 | Tạo B07-CM-A | Credit memo 400.000, tham chiếu CR-A/item nguồn |
| 28/12 10:05 | CM-A posted | JE-A1: giảm AR 400.000 |
| 28/12 11:00 | Tạo B07-DR-A | Request thu thêm 300.000; còn blocked |
| 29/12 09:00 | Phê duyệt DR-A | Yêu cầu thu thêm được duyệt |
| 29/12 09:10 | Gỡ block | Đủ điều kiện tạo debit memo |
| 29/12 09:30 | Tạo B07-DM-A | Debit memo 300.000 |
| 29/12 09:35 | DM-A posted | JE-A2: tăng AR 300.000 |

B07-DR-A được giả định tham chiếu B07-INV-A theo luồng hỗ trợ. Từ debit memo phải truy được request và invoice/item cần thu thêm. Không chỉ dựa vào cùng payer để gán debit memo vào chuỗi.

Mốc báo cáo A1: **28/12/2026 12:00**. Mốc báo cáo A2: **29/12/2026 10:00**.

### 8.3. Kiểm tra khoản credit 400.000 VND

~~~text
Giá gốc của phần bị ảnh hưởng = 20 × 200.000
                              = 4.000.000 VND

Giá sau giảm của phần đó = 20 × 180.000
                         = 3.600.000 VND

Khoản giảm = 4.000.000 – 3.600.000
            = 400.000 VND

Hoặc: 20 × 20.000 = 400.000 VND
~~~

Không credit toàn bộ 4.000.000 VND vì khách vẫn giữ hàng và chỉ được giảm giá. Không credit 2.000.000 VND bằng cách lấy cả 100 EA nhân 20.000 vì phạm vi được duyệt chỉ 20 EA.

Quantity 20 EA trong request/memo là cơ sở tính khoản giảm trong ca. Nó không làm quantity giao thực tế từ 100 EA xuống 80 EA. Không có returns hoặc đảo PGI.

Chuỗi cần kiểm tra:

~~~text
B07-INV-A/item 10
      → B07-CR-A/item liên quan
      → B07-CM-A/item liên quan
      → JE-A1/customer credit 400.000
~~~

Kiểm tra item mapping thay vì đòi số item phải trùng tuyệt đối giữa các loại chứng từ. Hệ thống có thể cấp số item khác; điều cần giữ là quan hệ đúng.

### 8.4. Kết luận tại cutoff A1

Tại 28/12 lúc 12:00:

| Đối tượng | Trạng thái theo ca | Được tính vào tác động FI không? |
|---|---|---|
| INV-A 20.000.000 | Đã posted | Có, +20.000.000 |
| CR-A 400.000 | Đã được billed thành CM-A | Không cộng thêm request |
| CM-A 400.000 | Đã posted | Có, −400.000 |
| DR-A 300.000 | Request còn blocked | Chưa tính vào tác động FI |
| DM-A | Chưa tồn tại tại cutoff | Không |

~~~text
Tác động billing/FI thuần tại A1
  = 20.000.000 – 400.000
  = 19.600.000 VND
~~~

Không tính 19.900.000 VND tại cutoff A1 chỉ vì người lập báo cáo biết request thu thêm. Đây mới là khoản đang đề nghị, chưa có debit memo posted.

Báo cáo phù hợp:

> Tại 28/12/2026 12:00 UTC+7, invoice 20.000.000 VND và credit memo 400.000 VND đã được đối chiếu FI; tác động thuần 19.600.000 VND. Debit memo request 300.000 VND còn blocked và chưa có billing/FI. Quantity đã giao vẫn 100 EA theo giả định không có giao dịch kho tiếp theo.

### 8.5. Kết luận tại cutoff A2

Đến 29/12 lúc 10:00, debit memo đã posted:

~~~text
Tác động thuần = 20.000.000 – 400.000 + 300.000
               = 19.900.000 VND
~~~

Journal entry tổng hợp để đối chiếu theo ca:

| Giao dịch | Debit | Credit |
|---|---|---|
| JE-A0, invoice | Customer AR 20.000.000 | 510700: 20.000.000 |
| JE-A1, credit memo | 519700: 400.000 | Customer AR 400.000 |
| JE-A2, debit memo | Customer AR 300.000 | 530700: 300.000 |

Tổng tăng AR từ invoice và debit memo là 20.300.000 VND; tổng giảm AR từ credit memo là 400.000 VND; tác động AR thuần là 19.900.000 VND. Không gọi 20.300.000 VND là số khách còn phải trả mà bỏ credit memo.

Do chưa có clearing, có thể vẫn thấy ba open items: invoice debit 20 triệu, credit memo credit 0,4 triệu và debit memo debit 0,3 triệu. Ca không giả định hệ thống đã tự đối trừ chúng thành một open item 19,9 triệu.

### 8.6. Các kiểm tra giúp phát hiện sai tham chiếu và trùng lặp

- Nếu CM-A thực tế tham chiếu invoice của payer khác, không chấp nhận chỉ vì amount là 400.000.
- Nếu CR-A và CM-A đều xuất hiện trong báo cáo amount, loại request khỏi phép tổng tác động FI để tránh giảm hai lần.
- Nếu có thêm CM-A2 cũng giảm cùng 400.000 cho cùng 20 EA/lý do, tổng có thể sai 400.000 dù mỗi memo đều cân bằng.
- Nếu DR-A bị rejected trước khi billing, nó không làm tăng AR; phải kiểm tra có DM nào đã tạo trước đó hay không.
- Nếu CM-A tạo nhưng chưa posted tại cutoff, báo trạng thái SD riêng; không coi FI đã giảm chỉ từ số memo.
- Nếu output CM-A đã gửi mà chưa có bằng chứng FI phù hợp, kiểm tra trạng thái và thiết kế output, không dùng email thay journal entry.

## 9. Tình huống B: hủy invoice đã posted rồi lập lại

### 9.1. Dữ kiện độc lập

Invoice B07-INV-B có net 12.000.000 VND, đã posted, chưa thanh toán, chưa clearing. Không thuế hoặc ngoại tệ trong ca. Nguồn billing là B07-DEL-B; quantity 60 EA, đơn giá bị ghi 200.000 VND/EA. Giá đúng phải là 190.000 VND/EA.

Quy trình đã duyệt chọn full cancellation và lập invoice mới. Trước khi hủy, hồ sơ xác nhận không có credit/debit memo khác trong chuỗi, không có yêu cầu returns và không có đảo PGI.

| Chứng từ | Quan hệ và giá trị giả định |
|---|---|
| B07-INV-B | Invoice gốc, +12.000.000 |
| B07-CAN-B | Cancellation toàn bộ INV-B, tác động −12.000.000 |
| B07-INV-B2 | Invoice thay thế từ nguồn mở lại, 60 × 190.000 = +11.400.000 |

Giả định cancellation đã hoàn tất xử lý FI đúng phạm vi hệ thống và invoice thay thế cũng posted thành công.

### 9.2. Tính và chứng minh kết quả

~~~text
Giá trị đúng = 60 × 190.000 = 11.400.000 VND

Tác động thuần chuỗi
  = 12.000.000 – 12.000.000 + 11.400.000
  = 11.400.000 VND

Mức giảm so invoice gốc = 600.000 VND
~~~

Cần giữ ba sự kiện, không xóa INV-B rồi chỉ báo INV-B2 mà mất căn cứ thay thế. Cũng không cộng cả hai invoice thành 23.400.000 VND vì đã có cancellation 12 triệu.

Đối chiếu tối thiểu:

1. CAN-B tham chiếu đúng INV-B, đúng phạm vi toàn bộ.
2. INV-B mang trạng thái bị hủy, CAN-B có trạng thái xử lý phù hợp.
3. Journal entry gốc và đối ứng được tìm thấy, amount/currency/account khớp trong phạm vi ca.
4. Source item mở lại đúng mức để INV-B2 bill 60 EA một lần.
5. INV-B2 tham chiếu đúng nguồn và có giá 190.000.
6. Không có memo hoặc invoice khác khiến khoản giảm bị lặp.
7. Quantity đã giao không bị tự thay đổi chỉ từ cancellation billing.

### 9.3. Biến thể sai: credit memo cũ vẫn còn

Biến thể B2 bắt đầu từ một lịch sử khác: trước full cancellation, đã có credit memo 600.000 VND posted để giảm cùng lỗi giá. Sau đó người dùng vẫn hủy INV-B và lập lại INV-B2 11.400.000, nhưng chưa xử lý credit memo cũ.

~~~text
Chuỗi hiện có = 12.000.000 – 600.000 – 12.000.000 + 11.400.000
               = 10.800.000 VND
~~~

So với requirement 11.400.000, khách được giảm thêm 600.000 ngoài ý định. Không giải quyết bằng cách bỏ credit memo khỏi Excel vì nó vẫn là chứng từ có hiệu lực trong FI. Cần chủ billing/AR xác nhận và thực hiện phương án xử lý memo cũ theo quy trình, rồi đọc lại chuỗi.

## 10. Tình huống C: hủy billing chưa posted

B07-INV-C có net 7.500.000 VND, đã lưu nhưng chưa posted FI. Người kiểm tra đã xác nhận không có journal entry và không có partial posting trong phạm vi ca. Quy trình cho phép full cancellation; B07-CAN-C được tạo.

Giả định hệ thống theo hành vi Cloud Public Edition được dẫn ở mục 6.2: cả gốc và cancellation nhận posting status E, không tạo journal entry cho cặp đó.

Kết luận:

| Câu hỏi | Kết quả |
|---|---|
| Billing gốc có còn hiệu lực để thu tiền không? | Đã bị hủy theo ca |
| Có journal entry gốc cần đối ứng không? | Không có theo dữ kiện đã xác minh |
| Có cần tự tạo debit/credit FI 7,5 triệu để cặp cân bằng không? | Không |
| Tác động FI của cặp INV-C/CAN-C | 0 |
| Có thể xem nguồn để lập billing đúng không? | Kiểm tra nguồn mở lại và quy trình trước khi lập |

Báo cáo sự kiện có thể vẫn liệt kê hai chứng từ SD, còn báo cáo posted FI không cộng chúng thành +7,5/−7,5 triệu giả tạo. Số lượng billing document không phải số lượng journal entry phải có.

Nếu sau đó lập B07-INV-C2 7.200.000 và posted, tác động FI trong ca là 7.200.000. Đây là giả định bổ sung riêng; không được ghi như đã xảy ra khi hồ sơ chỉ có INV-C/CAN-C.

## 11. Tình huống D: hủy credit memo và thay bằng khoản giảm đúng

### 11.1. Dữ kiện độc lập

Invoice B07-INV-D là 8.000.000 VND, posted. Credit memo B07-CM-D đã posted 600.000 VND nhưng được phát hiện nhập sai amount; khoản giảm đúng được duyệt là 400.000 VND.

Không có payment, clearing, thuế, ngoại tệ hoặc tác động kho trong ca. Phương án được duyệt là hủy toàn bộ CM-D, rồi tạo credit memo đúng B07-CM-D2. Giả định mọi bước FI đều hoàn tất hợp lệ.

### 11.2. Đọc dấu theo đối tượng bị hủy

| Sự kiện | Tác động nghĩa vụ khách |
|---|---:|
| Invoice gốc | +8.000.000 |
| Credit memo sai | −600.000 |
| Cancellation của credit memo sai | +600.000 |
| Credit memo đúng thay thế | −400.000 |
| Thuần | +7.600.000 |

Nếu gán tất cả cancellation dấu âm, người lập báo cáo có thể tính 6.400.000 thay vì 7.600.000. Đó là lỗi quy tắc dấu, không phải lỗi amount trên SAP.

Kiểm tra cancellation D phải trỏ vào CM-D, không phải INV-D. CM-D2 phải có quan hệ và lý do đủ để xác định nó thay thế khoản credit sai, đồng thời truy được invoice/item gốc. Giữ cả cặp hủy trong lịch sử.

### 11.3. Kết luận không được suy ra

Kết quả 7.600.000 là tác động billing/FI thuần trước thanh toán trong giả định ca. Nó không tự chứng minh có một open item duy nhất 7,6 triệu; cần kiểm tra clearing. Nó cũng không phải giá trị hàng còn trong kho hoặc số tiền đã hoàn cho khách.

## 12. Tình huống E: invoice đã thanh toán, credit memo chưa phải hoàn tiền

Invoice B07-INV-E có giá trị 10.000.000 VND, đã posted. Khách thanh toán đủ 10.000.000, FI đã ghi và clearing invoice theo đúng dữ kiện ca. Sau đó một credit memo giảm giá 500.000 VND được duyệt và posted. Chưa có refund, đối trừ với invoice khác hoặc chứng từ điều chỉnh thanh toán nào.

Theo quy ước tác động:

~~~text
Invoice = +10.000.000
Payment áp vào giao dịch = –10.000.000
Credit memo = –500.000

Số dư trong phạm vi ca = –500.000 VND
~~~

Số âm thể hiện khoản credit cho khách trong phạm vi đơn giản này. Không báo “đã hoàn 500.000 VND” vì chưa có chứng từ ngân hàng/hoàn tiền.

Cần AR quyết định và thực hiện đúng quy trình: giữ credit cho giao dịch sau, đối trừ phù hợp hoặc hoàn tiền nếu được phép. Không tự reset clearing của invoice đã trả chỉ vì có credit memo mới.

Hồ sơ kết luận nên ghi:

> Invoice gốc đã được thanh toán và clearing theo dữ kiện ca. Credit memo 500.000 VND đã posted, còn chờ phương án xử lý credit/refund. Chưa có bằng chứng hoàn tiền.

Nếu yêu cầu thực tế là cancellation một invoice đã cleared, không áp nguyên trạng cách tính để thao tác. Cần đọc trạng thái clearing, các giao dịch liên quan và quy trình xử lý của hệ thống trước.

## 13. Kiểm chứng invoice correction request và các ca lệch dữ liệu

### 13.1. Cặp item không được cộng như hai khoản độc lập

Ca F độc lập: invoice B07-INV-F có 120 EA, đơn giá 100.000 VND/EA, net 12.000.000. Giá đúng là 98.000 VND/EA cho toàn bộ 120 EA. Không thuế, ngoại tệ hoặc thanh toán. Quy trình dùng invoice correction request với cặp credit/debit theo thiết kế.

~~~text
Giá trị gốc = 120 × 100.000 = 12.000.000
Giá trị đúng = 120 × 98.000 = 11.760.000

Tác động điều chỉnh = 11.760.000 – 12.000.000
                    = –240.000 VND
~~~

Cặp item biểu diễn hai vế để tính chênh lệch. Theo quy ước báo cáo, vế loại giá trị gốc là −12.000.000, vế thay bằng giá trị đúng là +11.760.000; tác động thuần −240.000.

Không cộng trị tuyệt đối thành 23.760.000 VND rồi gọi là credit. Cũng không cộng request −240.000 cùng credit memo posted −240.000 thành −480.000. Cần biết mỗi dòng thuộc request hay billing, và báo cáo đang đo sự kiện, giá trị đề nghị hay tác động FI.

Sau khi tạo memo theo quy trình, kiểm tra số tiền và chiều FI đúng −240.000 theo nghiệp vụ. Không suy loại billing hoặc dấu hiển thị chỉ từ việc giá trị còn lại dương/âm trên một màn hình. Đọc định nghĩa field và thiết lập của phạm vi đó.

### 13.2. Đúng amount nhưng sai invoice nguồn

Ca G độc lập: hai invoice của cùng payer đều có 20.000.000 VND. Khiếu nại thuộc INV-G1/item 10, nhưng credit memo được tạo tham chiếu INV-G2/item 10 với đúng amount 400.000.

Các phép đối chiếu tổng payer có thể vẫn đúng 39.600.000 VND sau credit, nhưng phân bổ khiếu nại và chuỗi tham chiếu sai. Cần đánh giá hậu quả với open items, payment allocation, dunning, báo cáo theo invoice và hồ sơ khách hàng.

Không sửa text “INV-G1” rồi coi liên kết hệ thống đã đúng. Hành động sửa phải xử lý đúng đối tượng/chứng từ và được đọc lại sau đó.

### 13.3. Quantity đúng nhưng đơn vị hoặc cơ sở giá sai

Ca H độc lập: khoản giảm được duyệt là 15.000 VND/EA cho 24 EA, tổng 360.000 VND. Request nhập 2 BOX với quy đổi 1 BOX = 12 EA nhưng amount condition lại là 15.000 VND/BOX.

Nếu hệ thống tính theo 2 BOX, khoản giảm chỉ 30.000 VND, sai 330.000. Chỉ so quantity quy đổi 24 EA là chưa đủ; phải kiểm tra UoM của condition và pricing unit.

Ngược lại, một giá 15.000 VND/100 EA không được đọc như 15.000 VND/EA. Hồ sơ evidence phải giữ quantity, unit, pricing unit và amount cuối.

### 13.4. Ngoại tệ và tax có thể làm đối ứng không khớp một phép nhân đơn giản

Khi memo/cancellation ở ngày khác invoice, giá trị quy đổi hoặc thuế có thể chịu thiết lập riêng. Không tự chọn tỷ giá gốc hoặc tỷ giá hiện tại nếu chưa biết quy tắc.

Khi kiểm tra:

1. So transaction currency trước.
2. Tách net, tax, gross.
3. Đọc posting date, exchange rate và local currency amount thực tế.
4. Tìm các dòng chênh lệch hoặc rounding được hệ thống tạo nếu có.
5. Xác nhận việc này phù hợp thiết kế và quyết định nghiệp vụ.

Không bỏ qua một local currency difference chỉ vì transaction currency đã bằng nhau. Cũng không tạo memo phụ để ép chênh lệch bằng 0 mà chưa xác định nguyên nhân.

### 13.5. Lịch sử theo cutoff phải giữ cả thời điểm nghiệp vụ và thời điểm biết

Một request được duyệt ngày 05/01 nhưng memo posted ngày 06/01 không làm giảm FI tại cutoff 05/01 nếu trước đó chưa có posting. Một cancellation được tạo ngày 06/01 không được tự ghi vào báo cáo “đã biết tại 31/12” như thể có sẵn.

Cần giữ:

- Billing/posting date để phân tích kỳ.
- Creation/change time để biết sự kiện đã ghi nhận lúc nào.
- Cutoff báo cáo và thời điểm trích xuất.
- Bản bổ sung khi phát hiện chứng từ đến sau.

Nếu báo cáo có điều chỉnh kỳ trước, nêu chính sách và phiên bản rõ. Không âm thầm thay kết quả lịch sử vì người kiểm tra hiện tại đã biết nhiều hơn.

## 14. Quy trình kiểm chứng từ đầu đến cuối

### 14.1. Bước 1 — Xác định câu hỏi và phạm vi

Bắt đầu từ một câu hỏi cụ thể, ví dụ:

> “Invoice X đã được giảm đúng 400.000 VND cho item 10 và không có điều chỉnh trùng đến cutoff hay chưa?”

Câu hỏi này khác “invoice X còn bao nhiêu tiền phải thu?” và khác “khách đã được hoàn tiền chưa?”. Mỗi câu cần nguồn khác nhau.

Ghi system/client, company code, payer, currency, invoice/item, cutoff và các phạm vi loại trừ. Xác định chủ SD Billing, sales approval, FI/AR và kho nếu có tác động logistics.

### 14.2. Bước 2 — Chụp dữ kiện invoice gốc

Đọc invoice gốc trước khi nhìn memo:

- Type/category và accounting relevance.
- Payer, company code, sales organization, currency.
- Item/material, quantity/UoM, pricing unit.
- Net, tax, gross và các condition liên quan.
- Nguồn billable, predecessor item và status.
- Journal entry, account và customer line.
- Payment, clearing, cancellation hoặc adjustment đã tồn tại.

Không lấy PDF đầu tiên trong email làm nguồn duy nhất. Nó có thể là preview hoặc output cũ. Khi cần chứng minh FI, mở journal entry liên kết.

### 14.3. Bước 3 — Thu thập toàn bộ hậu chứng từ

Từ invoice gốc, tìm:

1. Credit memo requests và debit memo requests, kể cả rejected/blocked nếu cần lịch sử.
2. Invoice correction requests.
3. Credit/debit memos thực tế.
4. Cancellation của invoice hoặc memo.
5. Invoice thay thế/rebilling.
6. Journal entries và clearing/payment/refund liên quan.

Mở rộng từ từng memo đến các chứng từ tiếp theo của nó. Chỉ đi một cấp từ invoice có thể bỏ sót cancellation của credit memo.

Kiểm tra filter ngày, status, document category và quyền. Nếu báo cáo chỉ lấy active billing, giữ quy tắc riêng để vẫn truy được lịch sử hủy khi cần.

### 14.4. Bước 4 — Dựng bảng quan hệ item

Mỗi cạnh quan hệ nên có:

| Từ chứng từ/item | Đến chứng từ/item | Loại quan hệ | Phạm vi | Bằng chứng |
|---|---|---|---|---|
| Invoice/item | Request/item | Đề nghị điều chỉnh | Quantity/value/lý do | Document flow và item reference |
| Request/item | Memo/item | Billing từ request | Phần đã billed | Item data/status |
| Invoice hoặc memo | Cancellation | Hủy | Toàn bộ hoặc item cụ thể | Cancellation reference/status |
| Nguồn billable | Invoice thay thế | Rebilling | Quantity/value mới | Predecessor và billing status |
| Billing | Journal entry | Chuyển FI | Amount/account | Linked accounting document |
| FI item | Clearing/payment/refund | Xử lý AR | Item/amount | FI relationship |

Bảng là cách ghi evidence; không yêu cầu tạo thêm quan hệ nếu quy trình hệ thống không có cạnh trực tiếp. Khi quan hệ nghiệp vụ chỉ được giữ trong hồ sơ phê duyệt, ghi rõ nguồn đó và giới hạn thay vì giả lập một link SD.

### 14.5. Bước 5 — Đối chiếu request và quyền tiếp tục

Kiểm tra lý do, amount/quantity được duyệt, approval, block và rejection ở item/header. Nếu request được thay đổi sau khi duyệt, xác nhận quy trình phê duyệt lại của triển khai khi áp dụng.

Request có nhiều item: xác định item nào đã billed, bị reject hoặc còn mở. Không cộng toàn bộ request nếu chỉ một phần đã thành memo.

Nếu có memo trực tiếp từ invoice, kiểm tra đường xử lý này được phép và có đủ bằng chứng phê duyệt ngoài request theo thiết kế. Không tự tạo thêm request sau sự kiện chỉ để làm chuỗi trông đầy đủ.

### 14.6. Bước 6 — Đối chiếu amount và dấu ở billing

Tạo bảng cho từng billing item:

| Trường | Giá trị cần ghi |
|---|---|
| Loại chứng từ và vai trò | Invoice, credit, debit, cancellation của đối tượng nào |
| Predecessor/item | Đúng quan hệ cần kiểm tra |
| Quantity/UoM/pricing unit | Đúng cơ sở điều chỉnh |
| Net/tax/gross/currency | Không trộn cơ sở |
| Giá trị hiển thị và debit/credit | Giữ nguồn gốc |
| Tác động chuẩn hóa | Tăng/giảm nghĩa vụ theo quy ước báo cáo |
| Posting status | Đã FI hay còn chờ |
| Bị hủy bởi | Chứng từ và phạm vi nếu có |

Nếu quantity không thay đổi mà amount đổi, ghi là price/value adjustment theo dữ kiện. Nếu có returns thật, đối chiếu riêng chứng từ kho và lượng nhận.

### 14.7. Bước 7 — Đối chiếu FI/AR

Đọc journal entry của các billing liên quan và kiểm tra:

- Key đầy đủ: company code, fiscal year, document number.
- Customer/payer và đối tượng phải thu đúng thiết kế.
- Account doanh thu, giảm trừ, phụ phí và thuế nếu có.
- Amount, currency, debit/credit và posting date.
- Quan hệ cancellation/reversal khi cần.
- Clearing document/date, open amount và payment/refund.

Không mặc định một billing luôn có đúng một số dòng FI, hoặc số billing bằng số FI. Theo dõi mọi accounting document liên quan mà hệ thống cung cấp trong phạm vi.

Nếu một memo chưa posted, ghi lỗi hoặc trạng thái pending và owner. Không đưa amount đó vào tổng posted FI; có thể báo riêng tổng đã duyệt/chưa posted để vận hành theo dõi.

### 14.8. Bước 8 — Tính thuần theo một trong hai phương pháp nhất quán

**Phương pháp sự kiện:** giữ invoice/memo/cancellation với tác động chuẩn hóa và cộng tất cả sự kiện thuộc phạm vi. Cặp hủy triệt tiêu theo tác động thực tế.

**Phương pháp hiệu lực hiện tại:** chọn những billing/item còn hiệu lực theo quy tắc rõ ràng, rồi đối chiếu với lịch sử hủy và FI để không bỏ sót.

Không dùng lẫn: vừa loại invoice bị hủy khỏi tập, vừa trừ cancellation của nó lần nữa. Ví dụ, invoice +12 triệu và cancellation −12 triệu: nếu bỏ invoice nhưng vẫn giữ cancellation, báo cáo sẽ sinh −12 triệu sai.

Báo cáo FI còn cần xét posting status. Cặp chưa posted không được giả lập thành hai bút toán đã posted chỉ để tổng bằng 0.

### 14.9. Bước 9 — Kiểm tra trùng lặp và phần còn mở

Nhóm các điều chỉnh theo invoice/item, lý do, phạm vi quantity/value và trạng thái để phát hiện:

- Hai request cùng đề nghị một khoản.
- Memo trực tiếp và memo từ request cùng xử lý một khiếu nại.
- Credit cũ còn hiệu lực sau rebilling đã bao gồm giảm giá.
- Cancellation của credit memo bị bỏ sót.
- Phần request chưa billed nhưng header đã được đọc như hoàn tất.
- Quantity/amount vượt phạm vi duyệt.

Không mặc định vượt invoice gốc luôn bất hợp lệ trong mọi quy trình; một số yêu cầu đặc biệt có thể có căn cứ riêng. Khi vượt phạm vi ca hoặc requirement, mở ngoại lệ và xác nhận với chủ nghiệp vụ.

### 14.10. Bước 10 — Đọc lại sau xử lý và chốt kết luận

Sau một thao tác được phép, đọc lại trạng thái đích, document flow, amount và FI. Nếu gặp timeout, kiểm tra có kết quả đã tạo chưa trước retry.

Kết luận nên có ba phần: điều đã chứng minh, điều chưa đủ dữ liệu và việc còn mở. Ví dụ:

> Credit memo đã posted đúng 400.000 VND và tham chiếu đúng item invoice. Chưa có clearing giữa credit memo và invoice; chưa có refund. Tổng FI thuần của chuỗi là 19.600.000 VND tại cutoff, còn debit request 300.000 VND chờ phê duyệt.

## 15. Ma trận ngoại lệ và tiêu chí đóng

| Ngoại lệ | Dấu hiệu | Chủ sở hữu cần phối hợp | Bằng chứng đóng |
|---|---|---|---|
| Request chưa được duyệt | Approval pending/rework | Sales approver | Kết quả duyệt hoặc từ chối đúng phạm vi |
| Billing block còn tồn tại | Không vào billing due list hoặc bị chặn | Sales/Billing theo quyền | Block xử lý đúng quy trình, item đủ điều kiện |
| Memo chưa posted | Có billing nhưng chưa có FI | Billing và FI | Journal entry đúng hoặc quyết định hủy phù hợp |
| Tham chiếu sai | Text đúng nhưng item source sai | SD Billing | Chuỗi chứng từ sửa đúng và đọc lại |
| Amount khác duyệt | Pricing/copy khác request | SD Pricing và approver | Amount/condition đúng hoặc phê duyệt thay đổi |
| Hủy chưa đối chiếu FI | SD canceled, FI chưa rõ | Billing/FI | Cặp gốc–hủy và tác động FI được xác minh |
| Credit trùng sau rebilling | Giảm giá được tính hai lần | Billing/AR | Chứng từ xử lý và tổng thuần đúng |
| Có credit nhưng chưa refund | Customer credit balance | AR | Đối trừ hoặc refund theo quyết định, nếu thuộc mục tiêu |
| Quantity logistics chưa rõ | Credit quantity bị hiểu là returns | Kho/Logistics | Chứng từ kho và lượng thực tế đúng |
| Nguồn/đích lệch do tích hợp | Timeout/ACK chưa đủ nghĩa | Integration và owner nghiệp vụ | Kết quả đích, log và chống trùng được đối chiếu |

Không đóng ngoại lệ bằng cách sửa tổng trong báo cáo thủ công. Nếu chứng từ vẫn sai, giữ ngoại lệ mở hoặc ghi quyết định chấp nhận được duyệt với phạm vi rõ.

Tiêu chí hoàn tất nên có lớp:

1. Request được xử lý hết theo quyết định.
2. Billing adjustment đúng quantity/value/reference.
3. FI posted và account đúng.
4. Clearing/refund hoàn tất nếu đó là mục tiêu.
5. Logistics/thuế/output liên quan được xử lý trong phạm vi yêu cầu.
6. Hồ sơ và báo cáo giữ được lịch sử.

Một nhiệm vụ có thể hoàn tất phần billing nhưng còn chờ AR. Khi báo cáo, dùng tên lớp rõ để người nhận không hiểu nhầm là toàn bộ giao dịch đã kết thúc.

## 16. Bài tập độc lập

Các bài dưới đây không cộng dồn với nhau. Tất cả amount là VND; không thuế, ngoại tệ, accrual hoặc tác động kho trừ khi đề nêu rõ. Viết lời giải trước khi đọc đáp án.

### Bài 1 — Request và posted FI tại cutoff

Invoice B07-T1 là 16.000.000, đã posted. Credit memo request 800.000 đã được duyệt, gỡ block và tạo credit memo, nhưng credit memo chưa posted tại cutoff. Debit memo request 200.000 còn blocked, chưa có debit memo.

Yêu cầu:

1. Tác động FI đã posted trong chuỗi tại cutoff là bao nhiêu?
2. Có thể báo khách đã được credit 800.000 trong FI chưa?
3. Báo cáo vận hành nên giữ những amount/status nào riêng?
4. Bằng chứng nào còn thiếu để đóng phần credit?

### Bài 2 — Điều chỉnh một phần và quantity

Invoice B07-T2 có 80 EA, đơn giá 250.000/EA. Khách giữ đủ hàng. Quyết định chỉ giảm 25.000/EA cho 12 EA bị ảnh hưởng. Credit memo đúng đã posted; không có returns, đảo PGI, payment hoặc clearing.

Yêu cầu:

1. Tính giá trị invoice, khoản giảm và tác động thuần.
2. Quantity khách đã nhận có tự giảm còn 68 EA không?
3. Một credit memo khác đề nghị thêm cùng khoản cho cùng 12 EA/lý do. Cần kiểm tra gì trước khi tiếp tục?
4. Nếu invoice và credit memo chưa clearing, có được nói đã có một open item bằng tác động thuần không?

### Bài 3 — Full cancellation và rebilling

Invoice B07-T3 posted 14.000.000. Full cancellation của nó đã xử lý FI hợp lệ. Invoice thay thế posted 13.300.000. Không có chứng từ khác trong ca gốc.

Yêu cầu:

1. Tính tác động thuần theo phương pháp sự kiện.
2. Nếu báo cáo loại invoice cũ khỏi tập nhưng vẫn trừ cancellation 14.000.000, sai ở đâu?
3. Biến thể riêng: có credit memo cũ 700.000 vẫn còn hiệu lực, trong khi invoice thay thế đã bao gồm cùng khoản giảm. Tính thuần hiện có và phần sai lệch so với giá trị mong muốn 13.300.000.
4. Có được bỏ memo cũ khỏi báo cáo thay cho sửa nghiệp vụ không?

### Bài 4 — Cancellation của credit memo

Invoice B07-T4 posted 9.000.000. Credit memo 900.000 đã posted nhưng sai amount; nó được hủy toàn bộ và FI đã đối ứng. Credit memo đúng thay thế 600.000 đã posted. Không payment/clearing.

Yêu cầu:

1. Lập bảng dấu của bốn sự kiện.
2. Tính tác động thuần.
3. Cancellation trong ca làm tăng hay giảm nghĩa vụ khách so với ngay trước khi hủy?
4. Cần kiểm tra cancellation tham chiếu chứng từ nào?

### Bài 5 — Invoice correction request

Invoice B07-T5 có 50 EA, đơn giá 400.000, tổng 20.000.000. Giá đúng 390.000 cho toàn bộ 50 EA. Quy trình dùng correction request có cặp item; credit memo cuối cùng đúng delta đã posted. Invoice gốc còn hiệu lực; không có cancellation hoặc memo khác.

Yêu cầu:

1. Tính giá trị đúng và delta theo quy ước tăng nghĩa vụ dấu dương.
2. Có được cộng trị tuyệt đối hai vế request thành giá trị credit không?
3. Có được cộng request và credit memo posted cùng vào báo cáo FI không?
4. Tổng nghĩa vụ theo chuỗi là bao nhiêu trước thanh toán?

### Bài 6 — Đã trả tiền và thiếu bằng chứng

Invoice B07-T6 posted 6.000.000. Khách đã trả đủ, invoice đã clearing. Sau đó credit memo 300.000 posted. Chưa có refund hoặc đối trừ tiếp theo.

Một đồng nghiệp kết luận: “Đã giảm 300.000, nên đã hoàn tiền xong; có thể đóng toàn bộ hồ sơ.”

Yêu cầu:

1. Tính số dư trong phạm vi đơn giản của ca.
2. Phần nào trong kết luận đã được chứng minh và phần nào chưa?
3. Có phải tự reset clearing của invoice để xử lý credit memo không?
4. Nêu bằng chứng cần có nếu mục tiêu là hoàn tiền thực sự.

## 17. Hướng dẫn tự đối chiếu

### Đáp án bài 1

Tác động FI đã posted tại cutoff là **+16.000.000**. Credit memo đã tạo nhưng chưa posted không được trừ vào posted FI. Debit request chưa tạo memo cũng không được cộng.

Báo cáo có thể tách:

| Chỉ tiêu | Kết quả |
|---|---|
| Posted FI | +16.000.000 |
| Credit đã duyệt và đã tạo billing, chưa posted | 800.000 |
| Debit request còn blocked | 200.000 |
| Payment/clearing | Chưa có dữ kiện, không tự suy |

Để đóng phần credit, cần đọc trạng thái posting, journal entry đúng payer/account/amount/currency và chuỗi item reference. Nếu có lỗi, giao Billing/FI xử lý theo nguyên nhân. Không tạo FI thủ công để giả lập kết quả credit memo.

### Đáp án bài 2

~~~text
Invoice = 80 × 250.000 = 20.000.000
Credit = 12 × 25.000 = 300.000
Thuần = 20.000.000 – 300.000 = 19.700.000
~~~

Quantity đã nhận vẫn 80 EA theo dữ kiện. 12 EA là cơ sở giảm giá, không phải returns.

Trước khoản đề nghị mới, kiểm tra request/memo trước, status, phần quantity/value và reason đã được xử lý; xác nhận khoản mới có căn cứ độc lập hay là trùng. Không coi số request khác nhau là bằng chứng không trùng.

Chưa clearing thì không khẳng định có một open item duy nhất 19.700.000. Có thể tồn tại invoice debit 20 triệu và credit memo credit 300 nghìn riêng. Phép tính thuần và tình trạng clearing khác nhau.

### Đáp án bài 3

~~~text
Ca gốc: +14.000.000 – 14.000.000 + 13.300.000
        = 13.300.000

Biến thể có credit cũ:
  +14.000.000 – 700.000 – 14.000.000 + 13.300.000
  = 12.600.000

Sai lệch so mong muốn = 12.600.000 – 13.300.000
                      = –700.000
~~~

Nếu đã bỏ invoice cũ mà còn trừ cancellation, báo cáo dùng lẫn hai phương pháp và giảm thêm 14 triệu không có đối ứng trong tập. Cần chọn phương pháp nhất quán.

Credit cũ còn hiệu lực phải nằm trong phép đối chiếu hiện trạng. Cần xử lý chứng từ theo phương án được duyệt; không xóa khỏi báo cáo để che khoản giảm hai lần.

### Đáp án bài 4

| Sự kiện | Tác động |
|---|---:|
| Invoice | +9.000.000 |
| Credit memo sai | −900.000 |
| Hủy credit memo sai | +900.000 |
| Credit memo đúng | −600.000 |
| Thuần | +8.400.000 |

Hủy credit memo làm tăng lại nghĩa vụ 900.000 so với ngay trước bước hủy vì nó đối ứng khoản giảm trước đó. Cancellation phải tham chiếu credit memo sai, không phải invoice gốc. Sau đó kiểm tra memo đúng truy được giao dịch/item nguồn và không có khoản giảm khác trùng.

### Đáp án bài 5

~~~text
Giá trị đúng = 50 × 390.000 = 19.500.000
Delta = 19.500.000 – 20.000.000 = –500.000

Tác động chuỗi = 20.000.000 – 500.000
               = 19.500.000
~~~

Hai vế correction request diễn giải giá trị gốc và thay thế; trị tuyệt đối 39.500.000 không phải khoản credit.

Request chưa phải một bút toán FI độc lập trong ca. Chỉ dùng memo posted −500.000 cho tổng posted FI, không cộng thêm request −500.000 thành giảm một triệu.

### Đáp án bài 6

~~~text
Invoice +6.000.000
Payment –6.000.000
Credit memo –300.000
Số dư phạm vi ca = –300.000
~~~

Đã chứng minh credit memo posted giảm nghĩa vụ 300.000; chưa chứng minh refund. Cần giữ công việc xử lý credit balance nếu mục tiêu bao gồm thanh toán cho khách.

Không tự reset clearing chỉ vì xuất hiện credit memo mới. AR cần xác định phương án theo quy trình và trạng thái thật. Nếu hoàn tiền, cần quyết định/ủy quyền phù hợp, chứng từ payment/refund, kết quả ngân hàng và clearing/quan hệ item theo thiết kế.

## 18. Mẫu hồ sơ và báo cáo kết quả

### 18.1. Sổ chuỗi tham chiếu

Có thể dùng bảng sau trong công cụ hồ sơ được chấp thuận:

| Nhóm hồ sơ | Chứng từ/item | Vai trò | Tham chiếu/item | Net/tax/gross | Currency | Posting | FI key | Clearing |
|---|---|---|---|---|---|---|---|---|
| Giao dịch A | … | Invoice | … | … | … | … | … | … |
| Giao dịch A | … | Credit request | … | … | … | Không cộng FI | … | … |
| Giao dịch A | … | Credit memo | … | … | … | … | … | … |
| Giao dịch A | … | Cancellation của … | … | … | … | … | … | … |
| Giao dịch A | … | Invoice thay thế | … | … | … | … | … | … |

Thêm cột amount chuẩn hóa nếu dùng để tổng hợp, kèm quy tắc dấu và cách xử lý cặp hủy. Giữ amount nguồn để người khác kiểm tra cách chuyển đổi.

Không dùng số hàng trong Excel làm chứng minh không trùng. Khóa phải đủ để phân biệt hệ thống, loại đối tượng và item. Nếu join một request nhiều item với một memo nhiều item, kiểm soát cardinality để tránh nhân dòng và tăng amount giả.

### 18.2. Phiếu đối chiếu một điều chỉnh

~~~text
SYSTEM / CLIENT / RELEASE:
NGƯỜI KIỂM TRA:
COMPANY CODE / PAYER:
CUTOFF / MÚI GIỜ / THỜI ĐIỂM TRÍCH XUẤT:

INVOICE GỐC / ITEM:
NGUỒN BILLABLE / ITEM:
LÝ DO / PHẠM VI ĐIỀU CHỈNH:
QUANTITY / UOM / PRICING UNIT:
NET / TAX / GROSS / CURRENCY:
AMOUNT ĐƯỢC DUYỆT:

REQUEST / TYPE / ITEM NẾU CÓ:
APPROVAL / BILLING BLOCK / REJECTION:
BILLING MEMO / TYPE / ITEM:
QUAN HỆ PREDECESSOR:
CANCELLATION / ĐỐI TƯỢNG BỊ HỦY / PHẠM VI:
INVOICE THAY THẾ NẾU CÓ:

PRICING/COPYING CẦN KIỂM TRA:
BILLING DATE / POSTING DATE / NGÀY NGHIỆP VỤ LIÊN QUAN:
POSTING STATUS:
JOURNAL ENTRY / COMPANY CODE / FISCAL YEAR:
G/L / CUSTOMER LINE / AMOUNT / DẤU:
PAYMENT / REFUND / CLEARING NẾU THUỘC PHẠM VI:

TÁC ĐỘNG CHUẨN HÓA CỦA TỪNG SỰ KIỆN:
TỔNG THUẦN VÀ PHƯƠNG PHÁP:
PHẦN ĐÃ POSTED / CHỜ POSTED:
KIỂM TRA ĐIỀU CHỈNH TRÙNG:
TÁC ĐỘNG KHO/THUẾ/OUTPUT CẦN THEO DÕI:
NGOẠI LỆ / OWNER / HẠN:
BẰNG CHỨNG ĐỌC LẠI:
KẾT LUẬN / GIỚI HẠN:
~~~

### 18.3. Tiêu chí chấp nhận kết quả

| Kết luận muốn ghi | Evidence cần có |
|---|---|
| Request đúng phạm vi | Invoice/item, reason, quantity/value và approval phù hợp |
| Credit/debit memo đã tạo đúng | Billing item, reference, conditions, amount/currency và status |
| FI đã điều chỉnh | Journal entry thực tế đúng account, payer, amount và chiều |
| Cancellation đã đối ứng đầy đủ | Đúng đối tượng bị hủy, phạm vi, status và FI khi cần |
| Rebilling không trùng | Nguồn billable, lượng/giá mới và toàn bộ memo cũ đã được xem xét |
| Tác động thuần đúng | Tập chứng từ đầy đủ, quy tắc dấu và cặp hủy nhất quán |
| Clearing hoàn tất | Chứng từ/date và các item được clearing đúng |
| Refund hoàn tất | Chứng từ thanh toán, kết quả ngân hàng và liên kết AR phù hợp |
| Hồ sơ có thể đóng | Các lớp trong phạm vi đạt tiêu chí, ngoại lệ có quyết định rõ |

Một báo cáo có thể đạt phần memo/FI và chưa đạt phần refund. Nêu đúng trạng thái này thay vì dùng một nhãn “Hoàn tất” chung.

### 18.4. Cách diễn đạt kết luận ngắn

Ví dụ một điều chỉnh đã FI nhưng còn AR:

> Credit memo đã posted đúng 400.000 VND cho invoice/item được duyệt. Tác động FI thuần chuỗi là 19.600.000 VND tại cutoff. Invoice và memo chưa clearing; chưa có refund. Phần billing đạt, phần AR tiếp tục theo dõi.

Ví dụ cancellation cần thêm bằng chứng:

> Billing gốc đã có trạng thái bị hủy và tìm thấy cancellation liên quan. Chưa đối chiếu được journal entry đối ứng trong phạm vi quyền hiện tại, nên chưa đóng phần FI. Billing/FI chịu trách nhiệm bổ sung evidence và đọc lại kết quả.

Ví dụ phát hiện khoản giảm trùng sau rebilling:

> Chuỗi hiện tại có invoice thay thế đã bao gồm giảm giá và một credit memo cũ còn hiệu lực. Tác động thuần thấp hơn giá trị mong muốn 700.000 VND. Cần xử lý chứng từ theo phương án được duyệt; chưa được loại memo khỏi báo cáo hiện trạng.

Chuỗi tham chiếu phải giải thích được cả lý do điều chỉnh, phần giá trị bị ảnh hưởng và kết quả kế toán. Khi một mắt xích chưa được chứng minh, giữ nó thành việc còn mở với người chịu trách nhiệm và evidence cần bổ sung.
