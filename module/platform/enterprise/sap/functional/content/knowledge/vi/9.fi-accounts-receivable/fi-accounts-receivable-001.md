# Dữ liệu khách hàng hoặc Business Partner theo vai trò và đơn vị tổ chức

## Mục tiêu và phạm vi

Một khách hàng đã có mã trong SAP chưa chắc đã dùng được cho mọi company code hoặc mọi sales area. Để kiểm chứng, cần trả lời ba câu hỏi: **đang dùng đối tác nào, trong vai trò nghiệp vụ nào, và ở đơn vị tổ chức nào?**

Bài này thuộc phạm vi SAP Functional, tập trung vào dữ liệu chủ phục vụ FI-AR và mối nối với SD. Người học sẽ đọc vai trò, company code data, sales area data, các trường kiểm soát và quan hệ partner functions để giải thích vì sao một giao dịch được phép hoặc bị thiếu dữ liệu.

Sau bài học, người học có thể:

- Phân biệt Customer trong SAP ERP/ECC với cách quản lý bằng Business Partner trong SAP S/4HANA.
- Đọc đúng vai trò FI Customer và Customer cho bán hàng.
- Xác định dữ liệu chung, dữ liệu theo company code và dữ liệu theo sales area.
- Phân biệt BP role, user business role, partner function, BP grouping và customer account group.
- Kiểm tra reconciliation account, payment terms, dunning, blocks và các dữ liệu SD liên quan trong đúng phạm vi.
- Xác định payer có phù hợp để ghi khoản phải thu hay không.
- Đề xuất mở rộng đúng dữ liệu thay vì tạo trùng khách hàng hoặc sửa một trường chung để xử lý lỗi cục bộ.

Các ví dụ dùng mã và tên giả lập. Chúng minh họa cách kiểm chứng, không phải bộ giá trị cấu hình để nhập trực tiếp vào hệ thống. Bài không yêu cầu thay đổi dữ liệu khách hàng thật hoặc thực hiện posting trên production.

## 1. Customer và Business Partner có quan hệ thế nào?

### 1.1. Cách nhìn trong SAP ERP/ECC

Customer master được dùng bởi FI-AR và SD. Cách phân chia quen thuộc là general data, company code data và sales area data. Các bộ phận dùng chung thông tin định danh, đồng thời duy trì phần riêng cho kế toán hoặc bán hàng.

SAP mô tả customer master cung cấp giá trị mặc định khi nhập chứng từ, dữ liệu điều khiển như reconciliation account và dunning, thông tin liên lạc, cùng dữ liệu phục vụ order processing, shipping và billing. [SAP Help — Customer master data, SAP ERP](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/5ae2bf5362ebb44ce10000000a174cb4.html).

Trong ECC, người dùng có thể gặp các giao dịch riêng cho góc nhìn FI, SD hoặc xử lý tập trung. Điều đó không có nghĩa ba góc nhìn là ba khách hàng độc lập.

### 1.2. Cách nhìn trong SAP S/4HANA

Business Partner là đối tượng chủ đạo để tạo và quản lý customer/supplier master trong SAP S/4HANA. Customer/Supplier Integration, thường gọi CVI, nối BP với dữ liệu customer/supplier tương ứng. [SAP Help — Business Partner Approach, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/25b46c8241fd4852bf7876d87bed8fd0.html).

Không hiểu việc dùng BP thành “không còn dữ liệu customer cho FI/SD”. Vai trò và dữ liệu customer vẫn cần tồn tại đúng để các nghiệp vụ sử dụng được.

Một BP có thể đồng thời là customer và supplier khi cùng đối tác có hai quan hệ kinh doanh. Dữ liệu đặc thù được bổ sung qua vai trò thích hợp thay vì mặc định tạo thêm một BP cho mỗi quy trình. [SAP Help — Business Partner, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/45efed579120bc12e10000000a4450e5.html?locale=en-US).

Điều cần kiểm chứng không phải chỉ là “tìm thấy BP”, mà là “đã có đúng dữ liệu customer cho vai trò và phạm vi cần dùng”.

### 1.3. BP number và customer number không luôn bằng nhau

BP có mã định danh của BP; customer có mã customer tương ứng. Tùy thiết lập CVI và number assignment, chúng có thể cùng số hoặc khác số.

Ví dụ học tập:

```text
BP number:       100800
Customer number: 200800
Quan hệ:         hai mã cùng trỏ tới đối tác đã được liên kết đúng
```

Không tìm customer 100800 rồi kết luận không tồn tại chỉ vì đã nhìn thấy BP 100800. Cần xem customer assignment/link trong chức năng được cấp quyền.

SAP mô tả cờ Same Number và mapping giữa BP grouping với customer/vendor account group; cùng số là một lựa chọn cấu hình, không phải điều kiện phổ quát để mọi BP có customer hoạt động. [SAP Learning — Managing Business Partners](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/managing-business-partners).

## 2. Năm khái niệm dễ bị gọi chung là “vai trò”

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| BP category | Đối tác thuộc dạng nào? | Person, Organization, Group |
| BP role | Đối tác tham gia trong ngữ cảnh nghiệp vụ nào? | FI Customer, Customer cho Sales |
| User business role/quyền | Người đang dùng SAP được xem hoặc làm gì? | Vai trò nhân sự quản trị master data, kế toán AR |
| Partner function trong SD | Đối tác làm nhiệm vụ gì trong giao dịch bán hàng? | Sold-to, ship-to, bill-to, payer |
| BP grouping/customer account group | Dữ liệu được đánh số và kiểm soát theo nhóm nào? | Grouping cho BP; account group cho customer |

Có quyền của kế toán AR không tự bổ sung FLCU00 cho một BP. Ngược lại, BP đã có FLCU00 không tự cấp quyền kế toán cho người dùng.

Một BP có role Customer không đồng nghĩa trong mọi sales order nó đều là payer. Partner function phải được đọc ở master data và chứng từ cụ thể.

BP category cũng không phải customer account group. Chọn Organization mô tả loại đối tác; nó không tự xác định rằng đây là customer nội địa, xuất khẩu hoặc một loại phân loại công nợ của dự án.

## 3. Hai vai trò customer và dữ liệu tổ chức tương ứng

### 3.1. Vai trò chuẩn thường gặp

| Vai trò BP chuẩn | Tên thường gặp | Phần dữ liệu trọng tâm |
|---|---|---|
| FLCU00 | FI Customer / Customer (Financial Accounting) | Company code data phục vụ FI-AR |
| FLCU01 | Customer / Customer (Sales) | Sales area data phục vụ SD |
| General Business Partner | Dữ liệu nền của BP | Định danh và thông tin dùng chung |

SAP Help phân biệt FLCU00 cho general data/company code data và FLCU01 cho general data/sales area data. [SAP Help — Customers: Creating a Customer Master Record, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/eda80453348d2851e10000000a44538d.html).

Tên hiển thị có thể khác theo ngôn ngữ hoặc cấu hình. Khi cần giải thích lỗi, ghi cả tên và technical key đang dùng trong hệ thống, tránh chỉ nói “vai trò Customer” mà không biết đang ở FI hay Sales.

### 3.2. Có role chưa đủ: phải có segment đúng tổ chức

Một BP có FLCU00 có thể đã có company code V100 nhưng chưa có V200. Một BP có FLCU01 có thể đã có sales area S100/10/00 nhưng chưa có S100/20/00.

Mô hình:

```text
BP / Customer đã liên kết
  ├─ General data
  ├─ FI Customer role
  │    ├─ Company code V100: dữ liệu riêng
  │    └─ Company code V200: dữ liệu riêng nếu đã mở rộng
  └─ Customer Sales role
       ├─ Sales area S100/10/00: dữ liệu riêng
       └─ Sales area S100/20/00: dữ liệu riêng nếu đã mở rộng
```

Role cho biết có ngữ cảnh nghiệp vụ; segment cho biết dữ liệu trong một phạm vi tổ chức cụ thể. Không tạo một role mới cho từng company code hoặc từng sales area chỉ vì cần thêm segment; bổ sung dữ liệu tổ chức dưới vai trò phù hợp.

SAP Learning mô tả FI Customer theo company code và Customer theo sales area, trong đó mỗi sales area có thể có shipping, billing và sales information khác nhau. [SAP Learning — Using Master Data in Sales](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/using-master-data-in-sales_a0aa80d2-c28a-4159-95fb-e7669b21f282).

### 3.3. Mức đầy đủ phải gắn với việc định làm

| Mức kiểm tra | Bằng chứng | Chưa được suy ra |
|---|---|---|
| BP tồn tại | Mở được mã, dữ liệu định danh | Đã có customer FI/SD |
| Customer role tồn tại | Có FLCU00/FLCU01 tương ứng | Mọi company code/sales area đều đã có |
| Segment tồn tại | Mở được đúng company code hoặc đủ bộ sales area | Các giá trị đều phù hợp |
| Segment được kiểm chứng | Trường cần thiết, trạng thái và mapping phù hợp | Toàn bộ quy trình end-to-end chắc chắn thành công |
| Giao dịch thử đạt | Kết quả trong đúng phạm vi test | Mọi khách, mọi tổ chức hoặc mọi chứng từ cũ đều tương tự |

Khẳng định “khách đã được tạo xong” nên được thay bằng mô tả rõ hơn: “đã có FI customer data cho V100 và sales data cho S100/10/00; chưa xác minh V200 hoặc sales area khác”.

## 4. Ba tầng dữ liệu cần đọc

### 4.1. General/central data

Những thông tin điển hình gồm tên, địa chỉ, thông tin liên lạc, bank details, tax/identification data theo phạm vi và phân loại phù hợp. Đây là dữ liệu dùng chung của đối tác, không được hiểu là một bản tên/địa chỉ riêng cho mỗi company code.

Các ứng dụng có thể trình bày cả general BP data và phần customer-specific general data. Vì vậy mô hình “ba tầng” là cách phân tích nghiệp vụ, không có nghĩa mọi trường trong vùng Basic Data đều là cùng một loại hoặc cùng quyền sở hữu.

Ví dụ: cần sửa tên pháp lý vì tên đã thay đổi thật là yêu cầu khác với việc bộ phận V200 muốn thấy một tên gọi nội bộ. Không thay tên chung chỉ để tạo một biến thể báo cáo cục bộ; phải xác định trường và quy trình phù hợp.

### 4.2. Company code data cho FI-AR

| Nhóm trường điển hình | Câu hỏi kiểm chứng |
|---|---|
| Reconciliation account | Công nợ customer được cập nhật vào G/L phải thu nào trong company code này? |
| Terms of payment | Giá trị mặc định nào phù hợp cho nghiệp vụ FI đang xét? |
| Payment methods/payment data | Các dữ liệu thanh toán/thu tiền được dùng theo quy trình nào? |
| Dunning/correspondence | Dunning procedure, khu vực/điều kiện liên quan và người phụ trách có đúng không? |
| Sort key và dữ liệu điều khiển | Hiển thị/phân bổ thông tin theo quy tắc nào? |
| Posting/payment blocks, status | Có hạn chế đúng phạm vi đang xét không? |
| Dữ liệu thuế theo yêu cầu địa phương | Có đủ và phù hợp với localization không? |

Danh sách không có nghĩa mọi trường đều bắt buộc trong mọi company code. Field control, quy trình và localization quyết định điều gì phải có.

### 4.3. Sales area data cho SD

Sales area là bộ **Sales Organization + Distribution Channel + Division**. Không dùng riêng sales organization làm khóa thay cho cả bộ.

| Nhóm dữ liệu điển hình | Câu hỏi kiểm chứng |
|---|---|
| Sales/order data | Currency, customer pricing procedure và điều kiện bán có phù hợp? |
| Shipping | Shipping conditions, delivering plant hoặc quy tắc giao hàng có phù hợp? |
| Billing/payment terms | Điều kiện thương mại và payment terms cho luồng bán hàng là gì? |
| Customer account assignment group | Dữ liệu phục vụ account determination của doanh thu có phù hợp? |
| Tax classifications | Phạm vi country/tax category và phân loại có đúng? |
| Partner functions | Sold-to, ship-to, bill-to, payer được xác định đúng ai? |
| Order/delivery/billing blocks | Có block tại sales area hoặc phạm vi rộng hơn không? |

SAP Best Practices liệt kê general data độc lập đơn vị tổ chức, company code data như reconciliation/payment terms và sales area data như ordering currency, delivering plant, payment terms, tax classification. [SAP Help — Required Organizational Units, Create Customer Master, Public Edition 2508](https://help.sap.com/docs/s4hana-best-practices/create-customer-master-bnd-982e94d5f072f9a0ade948ef90c00af1/required-organizational-units?locale=en-US&state=PRODUCTION&version=2508).

Không nhầm customer account assignment group trong Sales với reconciliation account trong FI. Một trường tham gia xác định tài khoản doanh thu theo cấu hình; trường kia nối customer subledger với G/L phải thu.

## 5. Company code và sales area liên quan nhưng không thay thế nhau

Company code là phạm vi kế toán. Sales area là phạm vi điều kiện bán hàng. Một khách hàng có thể có một company code segment và nhiều sales area segments, hoặc nhiều segment ở cả hai nhóm.

Sales organization được gán cho company code; một company code có thể có nhiều sales organizations, còn một sales organization thuộc một company code trong quan hệ cấu trúc tiêu chuẩn. [SAP Learning — Defining and Assigning the Enterprise Structure](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/providing-a-general-definition-of-the-enterprise-structure-in-sap-s-4hana_caeaf054-4564-4e5b-8824-86ac6b03cf5b).

Ví dụ giả lập:

| Sales area | Sales organization thuộc company code | Cần đọc |
|---|---|---|
| S100/10/00 | S100 → V100 | Dữ liệu bán hàng của bộ này; dữ liệu FI của customer/payer liên quan tại V100 |
| S100/20/00 | S100 → V100 | Một sales area khác dù cùng company code |
| S200/10/00 | S200 → V200 | Dữ liệu bán hàng khác và phạm vi FI V200 liên quan |

Có dữ liệu V100 không tự tạo S100/10/00. Có S100/10/00 không tự tạo S100/20/00. Có FLCU01 không tự tạo FI customer data ở V200.

Một số thiết kế có common distribution channel/division hoặc quy tắc tham chiếu dữ liệu. Nếu có, phải kiểm tra cấu hình được sử dụng trước khi kết luận thiếu segment; ví dụ trong bài giả định không có cơ chế dùng chung như vậy, trừ khi nêu riêng.

## 6. Các trường cần đọc kỹ từ góc nhìn công nợ phải thu

### 6.1. Reconciliation account thuộc đúng company code

Customer account là tài khoản chi tiết của khách hàng trong subledger. Reconciliation account là G/L account liên quan để tổng hợp công nợ. Hai mã không thay thế cho nhau.

Ví dụ giả lập, cùng customer 200800:

| Company code | Reconciliation account theo vai trò | Payment terms FI |
|---|---|---|
| V100 | Phải thu thương mại nhóm nội địa của V100 | FI-N30 |
| V200 | Phải thu thương mại nhóm phù hợp của V200 | FI-N45 |

Tên trong bảng là nhãn nghiệp vụ. Mã G/L thực tế phải tồn tại, được mở rộng và cấu hình đúng trong company code tương ứng.

Khi post invoice FI giản lược 10.000.000 VND ở V100, không thuế:

| Dòng | Nợ | Có |
|---|---:|---:|
| Customer 200800 | 10.000.000 | 0 |
| Doanh thu phù hợp | 0 | 10.000.000 |

Reconciliation account của company code được cập nhật từ posting vào customer. Không ghi thêm một bút toán Nợ reconciliation account 10 triệu rồi cộng thành phải thu 20 triệu.

SAP mô tả invoice tạo open item trên customer account và cập nhật reconciliation account tương ứng; đó là quan hệ tích hợp AR–G/L. [SAP Learning — Managing Accounts Receivable](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/managing-accounts-receivable_af769af4-e265-4bd5-8a46-7bda1ba03b38).

Nếu FI đi vào G/L khác dự kiến, xác nhận company code, customer thực tế và các điều kiện của nghiệp vụ trước khi sửa master data. Bài này xét invoice thông thường; special G/L hoặc quy tắc xác định tài khoản bổ sung có thể tạo nhánh khác.

### 6.2. Payment terms ở FI và SD có thể khác

Payment terms FI ở company code phục vụ giá trị mặc định của nghiệp vụ kế toán tương ứng. Payment terms ở sales area là điều kiện dùng trong luồng bán hàng theo quy tắc xác định/copy của chứng từ.

SAP Best Practices mô tả payment terms trong sales area được đưa vào sales order và được dùng thay cho terms ở company code trong nhánh minh họa. [SAP Help — Creating Customer Master Data: Sales Area Data, Public Edition](https://help.sap.com/docs/s4hana-best-practices/create-customer-hierarchy-6n3/creating-customer-master-data-sales-area-data?locale=es-ES).

Vì vậy không kết luận lỗi chỉ vì:

```text
Company code V100:       FI-N30
Sales area S100/10/00:   SD-N14
Sales area S100/20/00:   SD-N07
```

Cần so với thỏa thuận và giao dịch đang hỏi. Invoice FI trực tiếp và invoice có nguồn SD có thể nhận payment terms từ những đường dữ liệu khác nhau. Mở chứng từ, kiểm tra terms, baseline date và nguồn xác định thực tế, thay vì chỉ nhìn master data hiện tại.

Các mã FI-N30, SD-N14, SD-N07 ở đây là nhãn giả lập. Không suy rằng một mã SAP tiêu chuẩn luôn tương ứng 30, 14 hoặc 7 ngày chỉ từ tên.

### 6.3. Dunning và payment data cũng theo phạm vi

Cùng customer có thể được company code V100 và V200 quản lý thu hồi công nợ khác nhau. Kiểm tra dunning procedure và dữ liệu liên quan trong đúng company code/dunning area được triển khai. Không sao chép toàn bộ điều kiện V100 sang V200 chỉ vì khách có cùng tên.

Bank details chung của BP không đồng nghĩa mọi company code đều dùng cùng payment method hoặc cùng quy tắc thu tiền. Bank account, payment method, dữ liệu direct debit và các yêu cầu bổ sung phải được đọc theo chức năng thực tế, không gom thành một trường “ngân hàng”.

### 6.4. Block phải đọc đúng loại và đúng phạm vi

| Block/status | Phạm vi cần xác định |
|---|---|
| Posting block | Tất cả company codes hay chỉ company code đang xét? |
| Sales order block | Tất cả sales areas hay sales area cụ thể? |
| Delivery block | Đang ngăn bước giao hàng nào theo quy trình? |
| Billing block | Đang ngăn bước billing nào theo quy trình? |
| Payment block/status khác | Ảnh hưởng nghiệp vụ nào, nằm ở master hay ở document/item? |
| Deletion/archiving-related status | Chỉ là dấu hiệu xử lý master hay còn hạn chế khác? |

SAP phân biệt posting block theo tất cả hoặc một company code, và order/delivery/billing blocks theo tất cả hoặc một sales area. [SAP Help — Setting a Posting, Sales and Distribution, or Purchasing Block](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/9d6fbd534f22b44ce10000000a174cb4.html).

Không bỏ block chỉ để chạy qua lỗi. Xác nhận lý do, phạm vi và thẩm quyền xử lý. Một sales area không bị block không chứng minh company code posting cũng được phép; chiều ngược lại cũng không đúng.

## 7. Partner functions: ai mua, ai nhận, ai nhận hóa đơn, ai trả?

### 7.1. Bốn chức năng thường gặp

| Partner function | Ý nghĩa nghiệp vụ | Câu hỏi cần kiểm tra |
|---|---|---|
| Sold-to party | Bên đặt mua/đối tác đặt hàng | Điều kiện bán và sales area của bên này có phù hợp? |
| Ship-to party | Bên/địa điểm nhận hàng | Địa chỉ và dữ liệu giao hàng có đúng? |
| Bill-to party | Bên nhận hóa đơn | Thông tin gửi hóa đơn có đúng? |
| Payer | Bên chịu trách nhiệm thanh toán | Customer account/company code data dùng cho công nợ có đúng? |

Trong ca đơn giản, một customer đảm nhiệm cả bốn chức năng. SAP cũng cho phép một partner có nhiều functions; các functions không buộc phải là bốn đối tượng khác nhau. [SAP Help — Partner Type and Partner Function, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/0871bd534f22b44ce10000000a174cb4.html).

Hai chữ số/ký tự của partner function có thể được hiển thị theo ngôn ngữ. Tên “BP” trên một cột partner function tiếng Anh có thể chỉ Bill-to Party, không phải khẳng định một technical BP role. Nên đọc mô tả thay vì chỉ nhớ chữ viết tắt.

### 7.2. Payer ảnh hưởng cách xác định khách có khoản phải thu

Ví dụ độc lập:

| Chức năng trong giao dịch | Customer giả lập |
|---|---|
| Sold-to | 200800 — đơn vị đặt mua |
| Ship-to | 200801 — điểm nhận hàng |
| Bill-to | 200800 |
| Payer | 200900 — đơn vị thanh toán |

Trong luồng chuẩn đang xét, phải kiểm tra dữ liệu FI của payer 200900 ở company code ghi nhận công nợ, không mặc định lấy dữ liệu FI của sold-to 200800.

SAP nêu việc xử lý sales cần sales area data, và payer cần được duy trì trong accounting/company code view để phục vụ billing của nhánh đó. [SAP Help — Creating a Customer (Sold-To Party) Master Record, SAP ERP](https://help.sap.com/docs/SAP_ERP/82265744ff764efb8b48ef431235214c/eda80453348d2851e10000000a44538d.html).

Do đó, không áp yêu cầu “mọi ship-to đều phải có đầy đủ FLCU00 ở mọi company code” như quy tắc chung. Dữ liệu cần thiết phụ thuộc chức năng mà đối tác thực sự đảm nhiệm. Nếu ship-to đồng thời là payer hoặc tham gia nghiệp vụ FI riêng, cần kiểm tra thêm phạm vi đó.

Không đổi payer sang một customer khác chỉ để vượt thông báo thiếu company code data. Payer phải phản ánh thỏa thuận và partner determination được chấp nhận.

### 7.3. Kiểm tra cả master data và chứng từ

Partner functions trong master data là cơ sở đề xuất, nhưng giao dịch cụ thể có thể có partner đã xác định/copy khác. Khi phân tích một invoice hiện hữu:

1. Xem sold-to, bill-to, ship-to, payer trên chứng từ SD.
2. Xem company code và customer trên FI accounting document.
3. Đối chiếu customer đó với company code segment trong master data.
4. Chỉ ra quan hệ giữa payer của luồng và dòng AR thực tế theo nghiệp vụ.

Không sửa master data để làm nó giống một invoice cũ trước khi xác minh lịch sử và dữ liệu lúc chứng từ được tạo.

## 8. Category, grouping và account group cần tách riêng

### 8.1. Category mô tả loại đối tác

Person, Organization và Group quyết định bộ dữ liệu thích hợp để mô tả đối tác. Category là lựa chọn nền khi tạo BP; không dùng để biểu diễn company code hoặc phân loại nội địa/xuất khẩu.

Trong xử lý chuẩn, không coi category là một field tùy ý để đổi sau khi tạo. Nếu chọn sai, phải theo quy trình sửa dữ liệu và đánh giá đối tượng hiện hữu, không tự tạo thêm bản sao mà bỏ liên kết đang dùng.

### 8.2. Grouping và account group không phải một mã

BP grouping gắn với number assignment của BP. Customer account group tham gia kiểm soát customer master, chẳng hạn number assignment và field/partner-related controls theo cấu hình. CVI nối các thiết lập này.

SAP Help mô tả mapping grouping sang customer account group và lựa chọn Same Number trong number assignment cho BP → customer. Ví dụ cấu hình của một sản phẩm/country scope không phải mapping bắt buộc cho mọi hệ thống. [SAP Help — Making Settings for Customer/Vendor Integration](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/79781e03a08248de96ff4d84863488ef/5c8189abfed6435b854f6e73cd53f2f4.html).

Một số ứng dụng/phạm vi có flexible account group assignment khi grouping cho phép. Vì vậy người kiểm tra cần xem thiết lập thực tế, không giả định chỉ nhìn grouping là đã biết mọi lựa chọn account group. [SAP Help — Creating Customer Master Data: General Data](https://help.sap.com/docs/s4hana-best-practices/create-customer-master-bnd/creating-customer-master-data-general-data).

Nếu thêm role mà hệ thống báo lỗi đồng bộ hoặc bắt buộc field, kiểm tra role category, grouping/account group, number range và field control bằng thông báo cụ thể. Không đổi tên, số customer hoặc reconciliation account ngẫu nhiên để thử vượt lỗi.

### 8.3. BP role không phải customer account group

FLCU00/FLCU01 là các technical keys của role được dùng trong bài. Không nhập chúng thay cho mã customer account group hoặc cho rằng role quyết định luôn số reconciliation account.

Tài liệu KBA của SAP Public Edition chỉ rõ FLCU00 tương ứng customer company code data và FLCU01 tương ứng customer sales data khi lỗi thiếu appropriate role xảy ra. Đây là kiểm tra role, không phải đề nghị đổi account group. [SAP Support — KBA 2736246](https://userapps.support.sap.com/sap/support/knowledge/en/2736246).

## 9. Ca kiểm chứng: cùng một customer, ba phạm vi chưa đầy đủ giống nhau

### 9.1. Dữ kiện ban đầu

BP 100800, category Organization, tên “Công ty Minh Lâm — giả lập”, liên kết customer 200800. Việc hai mã khác nhau là đúng theo cấu hình của ca. Vai trò FLCU00 và FLCU01 đều đã có.

Giả định các sales areas trong bảng đã được cấu hình hợp lệ; không có common distribution channel/division, intercompany hoặc quy tắc tham chiếu dữ liệu làm thay đổi phép kiểm tra. Khi dùng customer 200800 trong các giao dịch chính của ca, chính customer này là payer.

| Phần dữ liệu | Trạng thái được cung cấp |
|---|---|
| General data | Tên, địa chỉ và thông tin định danh đã được xác nhận |
| Company code V100 | Có; reconciliation account phù hợp, FI terms FI-N30; không posting block |
| Company code V200 | Chưa có segment |
| Sales area S100/10/00 | Có; terms SD-N14; partner functions dùng 200800 làm payer; không block |
| Sales area S100/20/00 | Chưa có dữ liệu |
| Sales area S200/10/00 | Có; terms SD-N45; payer 200800; không block |
| Cấu trúc tổ chức | S100 thuộc V100; S200 thuộc V200 |
| Quyền người kiểm tra | Được xem toàn bộ dữ liệu trong bảng |
| Các điều kiện khác | Chưa kiểm chứng material, pricing, tax và toàn bộ quy trình end-to-end |

### 9.2. Yêu cầu A — Ghi nhận invoice FI ở V100

Từ góc độ phạm vi customer master, V100 đã có dữ liệu FI được cung cấp. Đây là điều kiện phù hợp để tiếp tục kiểm tra invoice FI ở V100.

Kết luận không nên là “giao dịch chắc chắn post được”, vì vẫn cần dữ liệu chứng từ, kỳ kế toán, quyền, thuế và các kiểm soát khác. Nên nói:

> Customer 200800 đã có company code data tại V100; reconciliation account và FI terms được xác nhận trong ca. Phần customer master theo phạm vi này đạt để tiếp tục kiểm chứng giao dịch FI.

### 9.3. Yêu cầu B — Dùng khách trong sales area S100/20/00

FLCU01 đã có nhưng segment S100/20/00 chưa có theo giả định. Dữ liệu S100/10/00 không tự thay thế vì khác distribution channel và không có cơ chế dùng chung trong ca.

Hướng xử lý: xác nhận cần mở rộng sales area S100/20/00 trên customer/BP hiện hữu, duy trì những giá trị cần thiết theo thỏa thuận và cấu hình; không tạo customer mới chỉ vì khác kênh.

### 9.4. Yêu cầu C — Billing/ghi nhận AR từ S200/10/00

Sales data của S200/10/00 đã có, nhưng payer là customer 200800 và chưa có company code V200. Phần FI phục vụ ghi công nợ ở V200 chưa sẵn sàng theo dữ kiện.

Hướng xử lý: kiểm tra và mở rộng FI customer data cho V200 theo quy trình được phép, gồm reconciliation account, terms, trạng thái và các trường cần thiết. Không dùng reconciliation account của V100 như một giá trị mặc định bất biến cho V200.

Kết luận phải chỉ đúng khoảng thiếu: “thiếu company code segment V200 của payer”, thay vì nói “BP thiếu role Customer” khi cả FLCU00/FLCU01 đều đã tồn tại.

### 9.5. Nếu người trả thật là customer khác

Đây là nhánh thay thế độc lập: thỏa thuận thực tế xác nhận payer 200900, và payer 200900 đã có FI data hợp lệ tại V200. Khi partner determination/chứng từ sử dụng đúng 200900, cần kiểm tra AR của 200900 ở V200 theo nhánh đó.

Không kết luận từ việc sold-to 200800 thiếu V200 rằng mọi khả năng billing đều bị thiếu FI data. Cũng không đổi payer chỉ để né việc mở rộng; thông tin phải phản ánh quan hệ kinh doanh thật.

### 9.6. Kết quả sau mở rộng phải có bằng chứng

Sau khi dữ liệu được bổ sung trong môi trường thực hành được phép, đọc lại:

- FLCU00 với đúng V200 và các field FI được chấp nhận.
- FLCU01 với đúng S100/20/00 và các field SD/partner functions.
- General data vẫn đúng định danh chung.
- Không tạo thêm customer/BP trùng với đối tượng đã có.
- Giao dịch kiểm thử dùng đúng payer, company code và sales area.

Save thành công là bằng chứng lưu dữ liệu; kết quả kiểm thử chứng minh thêm việc dữ liệu được sử dụng đúng trong nhánh. Hai bước cần được phân biệt trong biên bản.

## 10. Quy trình đọc dữ liệu trên hệ thống

### Bước 1 — Xác định giao dịch và đơn vị tổ chức

Trước khi mở BP, ghi yêu cầu cụ thể: FI invoice ở company code nào, sales order ở sales area nào, hay kiểm tra AR của payer trên billing document nào.

Nếu chỉ biết “khách không dùng được”, chưa đủ để chọn field cần xem. Thu thập thông báo, mã customer/BP, company code và đủ bộ sales organization/distribution channel/division nếu có SD.

### Bước 2 — Tìm đối tác hiện hữu và xác nhận mã

Dùng Maintain Business Partner/BP hoặc ứng dụng customer master được triển khai. Tìm theo mã đã biết; nếu thiếu mã, dùng tên, search term hoặc định danh được phép xem để kiểm tra trùng.

Đối chiếu BP number với customer number. Không tạo mới ngay khi một kiểu tìm kiếm không có kết quả. Có thể đang tìm mã customer trong trường BP, sai hệ thống, sai bộ lọc hoặc không có quyền.

### Bước 3 — Xem general data và danh sách roles

Xác nhận đúng danh tính, category, roles và trạng thái. Nếu có validity hoặc phạm vi thời gian của dữ liệu/role trong thiết kế, kiểm tra đúng thời điểm cần sử dụng.

Nếu không thấy company code hoặc sales area, kiểm tra đang chọn đúng role trước khi nói thiếu dữ liệu. SAP Public Edition có KBA về việc cần duy trì role tương ứng cho company code và sales data; chỉ có general data chưa đủ cho hai vùng này.

### Bước 4 — Chọn FI Customer và đúng company code

Trong Maintain Business Partner/BP, chọn FI Customer/Customer (Financial Accounting), rồi mở company code data và chọn đúng mã. Trong Manage Customer Master Data, mở phần Company Codes của customer tương ứng.

Ghi reconciliation account, terms và các trường kiểm soát cần thiết, cùng blocks/status. Không chỉ chụp tab có tiêu đề “Company Code” nhưng chưa cho thấy mã company code đang được chọn.

### Bước 5 — Chọn Customer Sales và đủ bộ sales area

Chọn vai trò Customer cho Sales, mở Sales and Distribution/Sales Areas, rồi xác nhận đủ ba mã. Đọc phần orders, shipping, billing, accounting/tax và partner functions theo phạm vi.

Tài liệu SAP Public Edition mô tả các điểm vào Maintain Business Partner và Manage Customer Master Data; sales area cần FLCU01, còn company code dùng FLCU00 trong các bước tương ứng. Cách bố trí màn hình có thể khác theo ứng dụng. [SAP Help — Manage Customer Master Data, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/55ae8c570c9b6b10e10000000a441470.html?locale=en-US&state=PRODUCTION&version=2608.500).

### Bước 6 — Xác minh payer và các đối tác liên quan

Nếu payer khác sold-to, mở đúng customer của payer và company code liên quan. Nếu giao hàng hoặc gửi invoice sai nơi, kiểm tra ship-to/bill-to và địa chỉ/partner data thích hợp, không vội sửa tên/địa chỉ chung của sold-to.

Với một chứng từ đã tồn tại, đọc partners trên chứng từ trước, rồi mới quay lại master data. Việc master đang có giá trị mới không chứng minh chứng từ cũ được tạo bằng cùng giá trị.

### Bước 7 — Phân biệt dữ liệu thiếu với không được phép xem

Một tab trống hoặc bị ẩn có thể liên quan role, segment, field control, ứng dụng, quyền hoặc dữ liệu chưa lưu. Phải xác định bằng thông báo và bằng chứng của phạm vi, không dựa riêng hình thức màn hình.

Ghi “chưa xác minh được do quyền/ứng dụng” khi chưa đủ quyền. Không gán role nghiệp vụ mới cho BP chỉ để thử mở một tab mà chưa xác định đúng loại vấn đề.

### Bước 8 — Ghi kết luận có phạm vi

```text
Đối tác: BP ... / customer ...
Giao dịch cần hỗ trợ: ...
Vai trò được kiểm tra: ...
Company code: ...; dữ liệu đã có/thiếu/chưa xác minh ...
Sales area: .../.../...; dữ liệu đã có/thiếu/chưa xác minh ...
Payer/partner functions liên quan: ...
Trường kiểm soát chính và trạng thái: ...
Thông báo/lỗi nếu có: ...
Kết luận: phần nào đã đủ; khoảng thiếu cụ thể; bước xác minh tiếp ...
```

Ở ECC, các giao dịch display như FD03, VD03 hoặc XD03 có thể phục vụ góc nhìn FI/SD/tập trung tùy hệ thống. Trong S/4HANA, ưu tiên BP và các ứng dụng master data được cấp quyền; giao dịch truyền thống có thể được thay thế hoặc điều hướng khác. Không mặc định Public Edition cung cấp cùng menu SAP GUI như ECC.

## 11. Mở rộng hoặc sửa dữ liệu: kiểm tra đúng tác động

### 11.1. Mở rộng không phải tạo một khách hàng mới

Khi đối tác đã đúng và chỉ thiếu V200, cần bổ sung company code segment V200 theo vai trò phù hợp. Khi thiếu sales area, cần mở rộng phạm vi sales đó nếu thực sự cần sử dụng.

Không nhân bản cùng đối tác chỉ để có một reconciliation account, payment terms hoặc kênh bán khác. Làm vậy có thể chia công nợ và lịch sử giao dịch sang nhiều mã mà không có căn cứ nghiệp vụ.

Ngược lại, không ép hai đối tác pháp lý/kinh doanh khác nhau thành một BP chỉ vì tên giống hoặc cùng tập đoàn. Xác minh định danh và thiết kế partner/address trước khi quyết định.

### 11.2. Copy/reference cần được kiểm tra lại

Dùng customer tham chiếu có thể giảm nhập liệu, nhưng không phải mọi giá trị của customer nguồn đều đúng cho customer mới hoặc company code mới.

Các nhóm dễ bị sao chép sai gồm:

| Nhóm | Rủi ro cần kiểm tra |
|---|---|
| FI | Reconciliation account, terms, dunning, payment methods và blocks không phù hợp |
| SD | Currency, tax classification, account assignment group hoặc điều kiện giao hàng sai |
| Partner functions | Giữ nhầm payer, ship-to hoặc bill-to của khách mẫu |
| Tổ chức | Chọn nhầm company code hoặc sales area gần giống |
| Định danh | Giữ dữ liệu tên, địa chỉ hoặc thông tin liên hệ của đối tác nguồn |

Sau copy, đọc lại đúng segment và partner functions. Save thành công không xác nhận các giá trị sao chép đã đúng với thỏa thuận.

### 11.3. Thay master data không tự giải thích lại chứng từ cũ

Khi điều kiện thanh toán hoặc reconciliation account được đổi, không mặc định các open items đã post đều tự nhận giá trị mới. Xem dữ liệu trên chứng từ và lịch sử thay đổi để xác định việc gì đã xảy ra.

SAP ERP nhấn mạnh việc thay reconciliation account sau khi đã có posting cần xử lý báo cáo/điều chỉnh thích hợp; thay sort key cũng có phạm vi ảnh hưởng đối với các posting sau thay đổi. Không dùng sửa master data như cách tự động chuyển toàn bộ lịch sử công nợ. [SAP Help — Changing a Customer Master Record, SAP ERP](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/2fd8d25320cd4608e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.06.latest).

Bài không yêu cầu đổi reconciliation account của customer đang có giao dịch. Nếu dự án cần thay đổi đó, phải đánh giá ảnh hưởng, quyền và quy trình được triển khai riêng.

### 11.4. Credit Management là phạm vi bổ sung

Có FLCU00 và payment terms không có nghĩa đã có mọi dữ liệu tín dụng. Trong SAP Credit Management, role UKM000, credit profile và dữ liệu credit segment là phạm vi riêng khi chức năng được dùng.

SAP mô tả credit master data gồm phần chung trên Credit Profile và phần theo credit segment; không coi credit limit là một field tự động có ở mọi company code của FI Customer. [SAP Help — Credit Master Data of Business Partner, SAP S/4HANA](https://help.sap.com/docs/PRODUCT_ID/7b24a64d9d0941bda1afa753263d9e39/faa59d153bf84212a5f0bbc829f9d364.html?locale=en-US&state=PRODUCTION&version=latest).

Nếu sales order bị credit block, xác định đúng phạm vi credit trước khi kết luận lỗi company code data hoặc tự thay payment terms.

## 12. Kiểm tra sau lưu trong môi trường thực hành

Không cần chạy cả quy trình giao hàng và thu tiền chỉ để chứng minh đã lưu một company code segment. Chọn kiểm tra đủ để xác nhận mục tiêu, rồi mở rộng nếu cần kiểm thử tích hợp.

| Mục tiêu | Kiểm tra dữ liệu | Kiểm tra giao dịch khi nằm trong bài thực hành được phép |
|---|---|---|
| Bổ sung FI data V200 | Mở lại FLCU00/V200, đối chiếu các field đã duyệt | Simulate hoặc post invoice mẫu theo yêu cầu môi trường test; đọc customer/company code/recon thực tế |
| Bổ sung sales area | Mở lại FLCU01 và đầy đủ ba mã | Tạo/đọc sales document mẫu và kiểm tra dữ liệu được xác định |
| Xác nhận payer khác sold-to | Đối chiếu master partner functions và FI data của payer | So partners trên SD với customer line trên FI |
| Sửa dữ liệu chung | Mở lại định danh và phạm vi ảnh hưởng | Kiểm tra kết quả chứng từ mới theo mục tiêu, không sửa lịch sử tùy ý |
| Xử lý lỗi không thấy tab | Xác định role, segment, quyền và ứng dụng | Không cần tạo chứng từ chỉ để thử quyền xem master |
| Xác nhận không tạo trùng | Tra cứu BP/customer link và định danh | Đối chiếu các mã đang được giao dịch sử dụng |

Với posting mẫu, kiểm tra đúng reconciliation account qua chứng từ kế toán. Với SD, kiểm tra terms và payer trên sales/billing document; không chỉ nhìn giá trị dự kiến từ master.

Phiếu kết quả nên ghi ít nhất: mã BP/customer, role, company code/sales area, thời điểm đọc lại, giá trị chính, trạng thái lưu và chứng từ test nếu có. Bài học có thể được hoàn thành bằng dữ liệu mô phỏng nếu không có quyền tạo/sửa.

## 13. Chẩn đoán các nhầm lẫn thường gặp

| Quan sát | Câu hỏi cần kiểm tra | Không nên làm ngay |
|---|---|---|
| Tìm thấy BP nhưng không post FI được | Đã có FLCU00 và company code cần dùng chưa? Có block/quyền/kỳ phù hợp không? | Tạo lại BP chỉ vì đã có mã nhưng lỗi |
| Có FLCU00 mà không thấy V200 | Đã tạo segment V200 hay chỉ V100? | Gán thêm role có tên gần giống |
| Có FLCU01 nhưng sales order không nhận customer | Đúng sales area và phạm vi dữ liệu dùng chung chưa? | Thay sales organization để né lỗi |
| Sales data đủ nhưng AR không tạo được | Payer nào, company code nào, dữ liệu FI và trạng thái ra sao? | Mặc định FI của sold-to là nguồn duy nhất |
| Payment terms FI/SD khác | Có chủ ý theo hợp đồng và nguồn chứng từ không? | Đồng bộ tất cả về một giá trị |
| G/L phải thu khác dự kiến | Đúng customer, company code và loại nghiệp vụ chưa? | Thêm một bút toán G/L thủ công để bù |
| Shipping/billing sai đối tác | Partners trên chứng từ và master xác định ai? | Sửa địa chỉ chung của sold-to |
| Không có tab Company Code hoặc Sales Area | Đúng role, ứng dụng, quyền và trạng thái dữ liệu chưa? | Kết luận chắc chắn thiếu customer |
| BP và customer khác số | Link CVI và number assignment của hệ thống thế nào? | Đổi số để ép chúng giống nhau |
| Copy master xong nhưng kiểm thử sai | Payer, terms, tax và tổ chức có bị giữ từ mẫu không? | Coi save thành công là dữ liệu đã đúng |
| Sales bị credit block | Có thuộc phạm vi UKM000/credit segment không? | Thay role FI hoặc bỏ block không có căn cứ |

Khi có lỗi CVI, giữ nguyên mã thông báo, đối tượng, role và bước save gây lỗi để phối hợp xử lý. Không sửa trực tiếp dữ liệu kỹ thuật hoặc xóa liên kết để thử. Một role nhìn thấy trên màn hình nhập chưa chứng minh dữ liệu customer đã được lưu và đồng bộ thành công.

## 14. Bài tập độc lập

### 14.1. Dữ kiện

Các dữ kiện dưới đây được dựng riêng, không cộng vào ca Minh Lâm ở trên.

Cấu trúc tổ chức:

- Sales organization S300 thuộc company code V300.
- Sales area S300/10/00 và S300/20/00 đã được cấu hình hợp lệ.
- Không có common distribution channel/division hoặc quy tắc tham chiếu thay thế segment trong bài.
- Người kiểm tra có đầy đủ quyền display cho mọi dữ liệu được nêu.

Đối tác A:

| Thành phần | Dữ liệu |
|---|---|
| BP/customer link | BP 300600 ↔ customer 400600, đúng theo cấu hình |
| Category/general | Organization; tên và định danh chung đã đúng |
| BP roles | Có FLCU01; chưa có FLCU00 |
| Company code data | Chưa có V300 hoặc V400 |
| Sales area S300/10/00 | Có, các trường yêu cầu đã được kiểm chứng |
| Sales area S300/20/00 | Chưa có |
| Partner functions cho S300/10/00 | Sold-to/bill-to là 400600; ship-to là 400601; payer là 400900 |

Đối tác P — payer:

| Thành phần | Dữ liệu |
|---|---|
| BP/customer link | BP 300900 ↔ customer 400900 |
| Roles | FLCU00 và FLCU01 |
| Company code V300 | Có, reconciliation account phù hợp; terms FI-P30; không posting block |
| Company code V400 | Chưa có |
| Sales area S300/10/00 | Dữ liệu phục vụ vai trò payer của ca đã được kiểm chứng |
| Các phạm vi khác | Chưa được cung cấp; không tự suy ra |

Ship-to 400601 đã có dữ liệu cần thiết để làm ship-to trong giao dịch đã cho. Không có dữ kiện nó làm payer hoặc tham gia FI riêng.

Yêu cầu:

1. Customer 400600 có đủ phần master FI để ghi invoice FI trực tiếp ở V300 vào chính account 400600 chưa?
2. Để kiểm tra SD giao dịch S300/10/00 theo partner functions đã cho, dữ liệu FI của ai tại V300 cần được đọc cho khoản phải thu?
3. Có thể chỉ vì 400600 chưa có FLCU00 mà kết luận mọi giao dịch bán hàng trong ca đều thiếu dữ liệu payer không?
4. Cần bổ sung phần dữ liệu nào nếu muốn dùng 400600 ở S300/20/00, với giả định của bài?
5. Có thể dùng dữ liệu FI V300 của 400900 thay cho V400 không?
6. BP 300600 và customer 400600 khác số có phải tự động là lỗi?
7. Có phải bắt buộc tạo FI data V300 cho ship-to 400601 chỉ vì nó nhận hàng không?
8. Nếu muốn cùng customer 400600 tham gia FI trực tiếp ở V300, nên tạo customer mới hay mở rộng đối tượng hiện hữu?
9. Một người muốn sửa payment terms của payer V300 để làm terms SD của sold-to thay đổi. Cần kiểm tra gì trước?
10. Dữ liệu trong bài có đủ để cam kết giao dịch end-to-end chắc chắn thành công không?

### 14.2. Phần tự đối chiếu

**Câu 1.** Chưa. Customer 400600 chưa có FLCU00 và chưa có company code V300. Cần bổ sung vai trò/dữ liệu FI thích hợp theo quy trình nếu nghiệp vụ FI trực tiếp đó được yêu cầu.

**Câu 2.** Đọc customer 400900 tại V300 vì đó là payer được cung cấp. Đối chiếu thêm customer line và company code trên FI khi có chứng từ thực tế.

**Câu 3.** Không. Payer 400900 đã có dữ liệu FI V300 phù hợp trong ca. Phân tích phải theo partner functions; không áp thiếu FI của sold-to thành thiếu FI của một payer khác đã đủ.

**Câu 4.** Mở rộng sales area S300/20/00 dưới vai trò Customer/FLCU01 của đối tượng hiện hữu, duy trì dữ liệu cần thiết và partner functions theo thỏa thuận. Role đã có không đồng nghĩa segment kênh 20 đã có.

**Câu 5.** Không. V300 và V400 là hai phạm vi company code. Muốn dùng payer ở V400 phải xác nhận/mở rộng dữ liệu phù hợp tại V400; không sao chép reconciliation account hoặc terms mà chưa đánh giá.

**Câu 6.** Không tự động là lỗi. Đề bài đã xác nhận link đúng theo cấu hình. Cần phân biệt BP ID và customer ID, không ép cùng số.

**Câu 7.** Không có cơ sở áp yêu cầu đó chỉ từ chức năng ship-to. Kiểm tra dữ liệu cần cho đúng chức năng; nếu sau này 400601 là payer hoặc có giao dịch FI riêng thì đánh giá phần FI tương ứng.

**Câu 8.** Mở rộng BP/customer hiện hữu sau khi xác nhận đúng định danh, role và dữ liệu cần thiết. Không tạo bản trùng chỉ vì thêm company code context.

**Câu 9.** Xác định đang kiểm tra terms FI company code, terms SD sales area hay terms đã được copy vào document. Đọc đúng payer/sold-to, company code, sales area và chứng từ; sửa một trường ở FI không phải cách chắc chắn đổi mọi terms của luồng SD.

**Câu 10.** Chưa đủ. Bài cung cấp phạm vi customer master, không xác nhận mọi material, pricing, tax, account determination, period, authorization hoặc trạng thái của chứng từ. Có thể kết luận phần master nào đã đạt, không cam kết toàn bộ quy trình.

### 14.3. Câu hỏi vận dụng

Một nhân sự nói: “Khách đã có FLCU00 và FLCU01 rồi, lỗi không thể do master data.” Hãy viết phản hồi trong hai hoặc ba câu.

Gợi ý:

> Hai vai trò xác nhận ngữ cảnh FI và Sales, nhưng vẫn cần kiểm tra đúng company code, đầy đủ sales area và các field/trạng thái trong từng segment. Nếu payer khác sold-to, phải đọc dữ liệu FI của đúng payer. Tôi sẽ đối chiếu các phạm vi đó với thông báo và chứng từ trước khi loại trừ master data.

## 15. Danh sách kiểm tra trước khi kết luận

- Đã xác nhận BP/customer link và đúng đối tác.
- Đã phân biệt category, BP role, user role, grouping/account group và partner function.
- Đã chọn đúng FLCU00/FLCU01 hoặc role được cấu hình tương ứng.
- Đã đọc đúng company code và đầy đủ bộ sales area.
- Đã kiểm tra reconciliation account, terms và trạng thái trong đúng segment.
- Đã phân biệt dữ liệu FI với điều kiện bán hàng SD.
- Đã xác định đúng payer và đối tác giao/nhận hóa đơn.
- Đã kiểm tra quyền, field control hoặc cơ chế dùng chung trước khi kết luận thiếu dữ liệu.
- Đã mở lại dữ liệu sau save và kiểm chứng giao dịch khi cần.
- Đã ghi rõ giới hạn thay vì gọi chung “khách đã tạo xong”.

Mô tả một customer hữu ích phải đủ **đối tác + vai trò + phạm vi tổ chức + dữ liệu kiểm soát**. Khi giữ bốn thành phần này, người làm FI-AR có thể phối hợp với SD và quản trị master data để sửa đúng khoảng thiếu, đồng thời giải thích vì sao cùng một BP hoạt động khác nhau giữa các company codes hoặc sales areas.
