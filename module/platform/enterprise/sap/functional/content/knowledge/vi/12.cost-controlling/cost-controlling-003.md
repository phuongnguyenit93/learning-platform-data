# Kiểm tra cách tổ chức cost element hoặc G/L account theo nền tảng

## 1. Kết quả cần đạt và phạm vi bài học

Một báo cáo chi phí thiếu dòng không luôn bắt nguồn từ chứng từ hạch toán sai. Tài khoản có thể chưa được tổ chức đúng cho CO, được duy trì ở sai phạm vi, bị bỏ khỏi nhóm báo cáo hoặc mang category không phù hợp với quy trình đang sử dụng. Ngược lại, một khoản không xuất hiện trong CO có thể là kết quả đúng của thiết kế kế toán. Người kiểm tra phải xác định nền tảng và mục đích sử dụng trước khi sửa dữ liệu chủ.

Bài thuộc chương **Kiểm soát chi phí** của **SAP_FUNCTIONAL**. Trọng tâm là kiểm tra dữ liệu chủ và kiểm chứng quy trình nghiệp vụ: từ chi phí mua hàng, chi phí bán hàng hoặc chi phí sản xuất đi vào FI/CO, đến luồng phân bổ nội bộ và báo cáo quản trị. Các bước đối chiếu giúp trả lời cả ba câu hỏi: số tiền thuộc loại chi phí nào, nằm ở đối tượng chịu phí nào và vì sao xuất hiện dưới tài khoản đó sau phân bổ.

Sau bài học, người học cần có khả năng:

- Nhận diện sự khác nhau giữa tổ chức cost element trong SAP ERP/ECC và tổ chức G/L account tích hợp cost element trong SAP S/4HANA.
- Tách account type, cost element category, account group và cost element group khi đọc dữ liệu chủ.
- Kiểm tra đúng chart of accounts, company code, controlling area và thời điểm liên quan.
- Xác định tài khoản phù hợp cho chi phí ban đầu, assessment và phân bổ hoạt động nội bộ.
- Phân biệt lỗi dữ liệu chủ, lỗi dẫn xuất đối tượng CO, lỗi phạm vi nhóm và lỗi lựa chọn báo cáo.
- Thiết kế phép thử có số tiền, đối tượng, dòng đối ứng và kết quả mong đợi; không kết luận chỉ từ thông báo lưu thành công.

Các mã công ty, tài khoản, nhóm và chứng từ trong bài là **dữ liệu giả định phục vụ học tập**. Chúng không phải danh mục tài khoản chuẩn SAP hoặc hướng dẫn áp dụng một hệ thống tài khoản pháp định cụ thể. Các ca có phạm vi và số tiền riêng; không cộng số dư giữa các ca. Không có dữ liệu thực hành riêng được cung cấp cho bài này.

## 2. Bắt đầu từ nền tảng, không bắt đầu từ mã giao dịch

### 2.1. Hai mô hình cần phân biệt

| Nội dung kiểm tra | SAP ERP/ECC theo mô hình cost element riêng | SAP S/4HANA theo mô hình tích hợp |
|---|---|---|
| Nơi thể hiện bản chất chi phí trong CO | Cost element master trong CO | G/L account với thuộc tính liên quan đến CO |
| Chi phí hoặc doanh thu ban đầu có liên quan CO | Primary cost/revenue element có tài khoản FI tương ứng | G/L account type Primary Costs or Revenue và category phù hợp |
| Chi phí luân chuyển nội bộ | Secondary cost element trong CO, không cần một G/L account FI tương ứng theo mô hình ECC | G/L account type Secondary Costs trong chart of accounts |
| Thao tác duy trì thường gặp | Công cụ dữ liệu chủ G/L và công cụ dữ liệu chủ cost element là các bước riêng | Duy trì qua dữ liệu chủ G/L account; không tạo một bản master cost element độc lập như ECC |
| Bằng chứng cần đối chiếu | G/L account, cost element trong controlling area và hiệu lực, chứng từ FI/CO liên quan | Các view dữ liệu chủ G/L, journal entry và chiều quản trị trên dòng chứng từ |
| Rủi ro khi dùng hướng dẫn của nền tảng kia | Bỏ quên bước duy trì cost element hoặc tạo trùng yêu cầu không cần thiết | Tìm cách tạo cost element độc lập hay bỏ secondary account khỏi kế hoạch chart of accounts |

SAP mô tả primary cost element trong ERP cần có G/L account tương ứng. Tài liệu hỗ trợ của SAP cũng phân biệt secondary cost element được sử dụng trong CO theo mô hình này. Vì vậy, câu nói “secondary cost element không có tài khoản FI tương ứng” phải gắn với **mô hình ERP/ECC**, không áp dụng thành quy tắc chung cho mọi nền tảng. [SAP ERP – Processing Cost Elements](https://help.sap.com/docs/SAP_ERP/16495edefb024a97bd918116c69026ed/aa9bef51bb3c3846e10000000a44538d.html), [SAP – Primary and Secondary Cost Elements](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361881781.html).

Trong S/4HANA, cost element là một loại G/L account và nằm trong chart of accounts; Universal Journal sử dụng trường Account bao quát các tài khoản đó. Tài liệu S/4HANA nêu việc duy trì qua G/L master, ví dụ FS00 hoặc ứng dụng quản lý chart of accounts ở phiên bản có hỗ trợ. [SAP S/4HANA – Cost Elements](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/82c2b70ff84c4eebb14fe45c12d5aed4.html).

### 2.2. Nhận diện hệ thống bằng chứng cứ

Trước khi dùng hướng dẫn thao tác, ghi lại sản phẩm, phiên bản và cách triển khai từ thông tin hệ thống được cấp quyền xem. Đối với S/4HANA, xác định đó là môi trường on-premise, Private Edition hay Public Edition; tiếp theo mới xác định ứng dụng và quyền hiện có. Có Fiori launchpad không tự chứng minh rằng toàn bộ hướng dẫn S/4HANA Cloud Public Edition áp dụng. Có SAP GUI cũng không tự chứng minh hệ thống là ECC.

Một phiếu kiểm tra nên ghi ít nhất:

| Thuộc tính | Câu hỏi phải trả lời | Ví dụ giả định |
|---|---|---|
| Sản phẩm và release | Đang kiểm tra ECC hay S/4HANA, release nào? | S/4HANA trong môi trường kiểm thử S410 |
| Cách triển khai | Bộ công cụ cấu hình và quản lý thay đổi nào được dùng? | Quy trình thay đổi của dự án đã được xác nhận |
| Client và môi trường | Đây là nơi đọc dữ liệu, tạo master hay chạy thử? | Client kiểm thử, chưa phải production |
| Operating chart of accounts | Tài khoản đang thuộc chart nào? | ZC41 |
| Company code | Chứng từ và company-code view thuộc công ty nào? | 4101 |
| Controlling area | Category và đối tượng CO được kiểm tra ở đâu? | CA41 |
| Ngày/kỳ | Ngày chứng từ, posting date, kỳ báo cáo và hiệu lực master là gì? | Posting date 15/06/N, kỳ 06/N |
| Ledger, currency, loại dữ liệu | Đang đọc actual hay plan, tiền tệ nào? | Actual, ledger đã chọn, VND |

Bộ nhận diện này ngăn một lỗi phổ biến: nhìn thấy tài khoản 611100 trên một màn hình rồi kết luận nó đã sẵn sàng ở mọi company code và controlling area. Mã số giống nhau chỉ có ý nghĩa sau khi khóa tổ chức và thời điểm cũng phù hợp.

### 2.3. Không đánh đồng tích hợp dữ liệu với đồng nhất mọi báo cáo

S/4HANA tích hợp FI và CO trong một môi trường dữ liệu chung. Điều đó giảm sự tách rời của mô hình dữ liệu, nhưng không làm mọi báo cáo có cùng phạm vi chọn. Hai báo cáo vẫn có thể khác nhau vì ledger, currency, kỳ, nhóm tài khoản, loại bút toán, đối tượng thực/thống kê hoặc cách trình bày giá trị phân bổ.

Do đó, nếu tổng FI là 120 triệu VND còn báo cáo cost center là 90 triệu VND, chưa thể nói còn thiếu một master cost element riêng trong S/4HANA. Trước hết phải xác định 30 triệu còn lại nằm ở tài khoản nào, có liên quan CO theo thiết kế hay không và có đang nằm ở internal order hoặc WBS ngoài bộ lọc cost center không. Phép đối chiếu phải đi từ dòng chứng từ đến điều kiện báo cáo.

## 3. Sáu khái niệm có tên gần nhau nhưng vai trò khác nhau

### 3.1. G/L account: tài khoản kế toán và, trong S/4HANA, cả tài khoản chi phí nội bộ

G/L account phân loại nội dung giá trị trên dòng kế toán. Trong S/4HANA, tài khoản chi phí thứ cấp cũng có mặt trong chart of accounts. Điều này không biến secondary cost account thành tài khoản để nhập mọi hóa đơn mua hàng hay mọi bút toán FI thủ công. Phải dùng đúng nghiệp vụ CO có hỗ trợ tài khoản đó.

Ví dụ, 611100 được thiết kế cho điện năng mua ngoài; 942100 được thiết kế cho assessment dịch vụ nội bộ. Hai tài khoản có thể cùng xuất hiện trong một báo cáo quản trị nhưng phục vụ các thời điểm khác nhau trong dòng chi phí. Tên “chi phí dịch vụ” trên cả hai không làm chúng có thể thay thế cho nhau.

### 3.2. G/L account type: phân loại tài khoản theo chức năng nền tảng

Đối với S/4HANA, các loại thường cần phân biệt trong bài này là:

| Loại | Ý nghĩa khi kiểm tra | Không nên suy diễn |
|---|---|---|
| Balance Sheet | Tài khoản bảng cân đối | Mọi tài khoản loại này đều là cost element thông thường |
| Nonoperating Expense or Income | Tài khoản kết quả kinh doanh theo thiết kế không vận hành như primary cost/revenue account | Cứ có chi phí trên P&L là phải đổi sang Primary Costs or Revenue |
| Primary Costs or Revenue | Tài khoản có chức năng cost/revenue element cho luồng ban đầu liên quan CO | Chỉ cần chọn loại là đủ, không cần category hoặc đối tượng CO |
| Secondary Costs | Tài khoản cho luồng chi phí nội bộ | Có thể dùng như tài khoản chi phí mua ngoài trong bút toán FI thông thường |

Một số release có các loại hoặc subtype bổ sung, chẳng hạn cho tài khoản tiền. Không dùng bảng rút gọn này để thay cho danh mục được hỗ trợ trên hệ thống. Điểm kiểm tra là **chức năng được cấu hình**, không phải học thuộc một danh sách rồi áp vào mọi release. SAP Learning giải thích rằng Primary Costs or Revenue và Secondary Costs có chức năng khác nhau, và secondary cost được dùng trong các giao dịch CO. [SAP Learning – Managing General Ledger Accounting: Integration Aspects](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/managing-general-ledger-accounting-integration-aspects_d594a794-f06f-419c-b943-a483e3523536).

### 3.3. Cost element category: quy định cách sử dụng nghiệp vụ

Category trả lời câu hỏi tài khoản/cost element được dùng trong loại giao dịch CO nào. Category không chỉ là mô tả để người xem báo cáo dễ hiểu. Chọn sai category có thể làm một chu trình không chấp nhận tài khoản hoặc tạo thiết kế không đáp ứng nhu cầu phân bổ.

Các category tiêu biểu để định hướng kiểm tra gồm 01 cho primary costs/cost-reducing revenues, 11 cho revenues, 12 cho sales deductions, 21 cho internal settlement, 41 cho overhead rates, 42 cho assessment và 43 cho internal activity allocation. Đây là phần chọn lọc; khả năng sử dụng còn phụ thuộc nền tảng, release và chức năng đã triển khai. Với doanh thu, cần kiểm tra quy tắc đối tượng nhận riêng; không lấy quy tắc của category 01 áp nguyên xi. [SAP – Cost Element Categories](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/8196ebe296f54f9990eca346df4e02b4.html).

Ví dụ kiểm tra:

- Dự án cần assessment nhưng tài khoản đang mang category 43: phải đối chiếu lại thiết kế; đổi số tài khoản trên chu trình chưa chắc giải quyết được nếu tài khoản thay thế cũng sai category.
- Dự án phân bổ hoạt động theo số giờ nhưng dùng category 42: cần lần về activity type và cơ chế allocation, không coi assessment là tên khác của phân bổ giờ.
- Dự án ghi giảm chi phí gốc: không tự chuyển thành revenue category chỉ vì dòng có dấu Có. Dấu Nợ/Có của một dòng không tự xác định category.

### 3.4. Account group: cách tổ chức và kiểm soát dữ liệu chủ tài khoản

Account group trong dữ liệu chủ G/L có thể liên quan đến tổ chức số tài khoản và trạng thái trường theo cấu hình được triển khai. Nó không phải cost element category và không tự tạo quy tắc assessment. Một account group có tên “Chi phí” không chứng minh mọi tài khoản trong đó đã được thiết lập chức năng CO phù hợp.

Khi màn hình ẩn hoặc bắt buộc một trường, cần kiểm tra cấu hình field control liên quan, quyền và ứng dụng. Không đổi cost element group để mong trường master xuất hiện; hai khái niệm giải quyết hai vấn đề khác nhau.

### 3.5. Cost element group: tập hợp dùng cho chọn dữ liệu và báo cáo

Cost element group gom các cost element/tài khoản liên quan theo mục đích quản trị. Nhóm có thể phục vụ báo cáo hoặc giới hạn dữ liệu nguồn của một nghiệp vụ. Việc thêm tài khoản vào nhóm không tạo giao dịch, không chuyển số dư sang đối tượng khác và không thay đổi category.

Một nhóm báo cáo có thể gồm các nhóm con như điện, lương, khấu hao và chi phí nhận phân bổ. Tài khoản ngoài nhóm vẫn có thể được hạch toán đúng; kết quả là báo cáo chọn nhóm không hiển thị nó. Ngược lại, việc một tài khoản có trong nhóm không chứng minh rằng nó tồn tại và được phép sử dụng tại mọi phạm vi tổ chức.

SAP có ứng dụng Manage Cost Element Groups với chức năng tạo, sửa, hiển thị và lọc nhóm theo chart of accounts ở phiên bản được tài liệu mô tả. Khả năng của app và phạm vi nhóm phải kiểm tra theo release thực tế. [SAP – Manage Cost Element Groups](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/d1ea4afc835e48f296568e4f1ade99c6-3195.html?locale=en-US&state=PRODUCTION&version=2023.latest).

### 3.6. CO object: nơi chịu phí, không phải loại chi phí

Cost center, internal order, WBS hoặc đối tượng lợi nhuận phù hợp trả lời câu hỏi ai hoặc hoạt động nào chịu giá trị. G/L account/cost element trả lời loại giá trị. Hai chiều này phải cùng đúng.

Nếu hóa đơn 30 triệu VND sử dụng đúng tài khoản điện nhưng gán sai cost center, sửa cost element group không khôi phục trách nhiệm chi phí. Nếu cost center đúng nhưng account type không đúng mục đích CO, chỉ nhập thêm cost center cũng không biến thiết kế tài khoản thành hợp lệ.

Quy tắc kiểm tra thực tế là xác định **đối tượng CO hợp lệ và cơ chế gán nhận thực sự của quy trình**. Không yêu cầu mọi dòng đều phải có cost center: một dòng có thể thuộc internal order hoặc WBS. Profit center cũng không phải vật thay thế chung cho một cost object thực khi nghiệp vụ yêu cầu đối tượng chịu phí. Khi có cả đối tượng thực và thống kê, phải đọc vai trò của từng trường thay vì cộng các dòng hiển thị như những chi phí độc lập.

## 4. Phạm vi tổ chức quyết định nơi cần kiểm tra

### 4.1. Ba lớp không được bỏ qua

Trong mô hình G/L của S/4HANA, cần phân biệt dữ liệu cấp chart of accounts, company-code-specific và controlling-area-specific. Account number và account type thuộc phạm vi chung của chart; một số thuộc tính như currency được duy trì theo company code; các thuộc tính CO như category cần được đọc ở đúng controlling area. Ứng dụng có thể trình bày ba lớp này bằng các view khác nhau. [SAP – G/L Account Master Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/381146531c9eac48e10000000a423f68.html).

Khi tài khoản xuất hiện ở chart-of-accounts view nhưng không hạch toán được tại company code 4102, không kết luận ngay account type sai. Company-code view có thể chưa được mở rộng, bị khóa hoặc thiếu điều kiện sử dụng khác. Ngược lại, mở rộng company-code view chưa chứng minh category CO đã được kiểm tra đúng ở CA41.

### 4.2. Quan hệ tổ chức cần xác nhận

Một company code được dùng để lập báo cáo tài chính; controlling area tổ chức kiểm soát chi phí. Trong mô hình nhiều company code cùng một controlling area, operating chart of accounts phải tương thích theo yêu cầu hệ thống. Bài tập SAP Learning mô tả các company code trong cùng controlling area dùng chung operating chart of accounts. [SAP Learning – Describing the Components of Management Accounting](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/describing-the-components-of-management-accounting).

Trong bài này, không suy từ một company code thành toàn bộ cấu trúc tập đoàn. Phép kiểm tra cần ghi rõ:

1. Company code trên chứng từ.
2. Operating chart of accounts được company code sử dụng.
3. Controlling area của company code và đối tượng CO.
4. Phạm vi mà category có hiệu lực.
5. Nhóm đang được báo cáo hoặc chu trình tham chiếu.

Nếu hai company code dùng chung chart nhưng thuộc controlling area khác nhau, đừng chỉ so description rồi kết luận thuộc tính CO giống nhau. Nếu chúng cùng controlling area, thay một thuộc tính cấp controlling area có thể ảnh hưởng cả hai. Phạm vi tác động phải dựa trên khóa dữ liệu chủ thực tế.

### 4.3. “Tài khoản đã có” chưa phải là một kết luận đầy đủ

Một câu kết luận có thể kiểm chứng nên có dạng:

> Trong hệ thống kiểm thử S410, tài khoản 611100 thuộc operating chart ZC41, có company-code view cho 4101, account type Primary Costs or Revenue và category 01 tại CA41. Posting date 15/06/N nằm trong thời gian sử dụng của đối tượng nhận CC-UT41. Dòng thử đã ghi nhận 12 triệu VND vào đối tượng đó và được hiển thị khi chọn đúng nhóm, kỳ, currency và ledger của phép thử.

Đây là kết luận về một phạm vi đã kiểm tra. Nó không chứng minh các company code khác, đối tượng khác hoặc các phương thức allocation khác đều hợp lệ.

## 5. Kiểm tra cost element trong SAP ERP/ECC

### 5.1. Trình tự kiểm tra primary cost/revenue element

Ở một hệ thống ECC được tổ chức theo mô hình cost element riêng, đi từ tài khoản FI tương ứng sang cost element trong CO. Các mã giao dịch thường gặp gồm FS00 cho G/L master, KA03 để hiển thị cost element, KA01 để tạo primary cost element và KA06 để tạo secondary cost element. Đây là chỉ dẫn định hướng cho môi trường có hỗ trợ; menu, quyền và quy trình phê duyệt thực tế vẫn phải được xác nhận.

Không tạo master ngay khi tìm không thấy. Trước tiên, kiểm tra đúng mã, controlling area và khoảng ngày; đọc cả thông báo bị hạn chế quyền. Kết quả “không có trong danh sách” có thể do điều kiện chọn chứ chưa phải bằng chứng không tồn tại.

| Bước | Bằng chứng đọc | Câu hỏi quyết định |
|---|---|---|
| 1 | G/L account trong chart của company code | Có đúng tài khoản tương ứng và đúng bản chất kế toán không? |
| 2 | Company-code segment | Tài khoản có sẵn và được phép dùng cho công ty thử nghiệm không? |
| 3 | Cost element trong controlling area | Có tồn tại đúng mã và category theo thiết kế không? |
| 4 | Khoảng hiệu lực | Posting date của nghiệp vụ có nằm trong khoảng phù hợp không? |
| 5 | CO object | Đối tượng nhận có tồn tại, đúng company code/controlling area và được phép ghi nhận không? |
| 6 | Dẫn xuất/gán tự động | Nếu người dùng không nhập đối tượng, hệ thống lấy từ đâu? |
| 7 | Chứng từ thử và báo cáo | Có ghi nhận vào đúng dòng chi phí, đúng đối tượng, đúng kỳ không? |

Không dùng việc tài khoản “có tên chi phí” để suy category. Không dùng việc cost element có trong nhóm để suy hiệu lực. Các điều kiện này phải được kiểm tra độc lập.

### 5.2. Hiệu lực phải gắn với ngày nghiệp vụ

Ca ECC độc lập dùng môi trường E310, chart ZC31, company code 3101 và controlling area CA31. Tài khoản FI 611310 dùng cho điện năng. Cost element 611310 có category 01, valid from 01/07/N; người dùng chuẩn bị ghi nhận chi phí với posting date 30/06/N. Giả định các điều kiện khác của phép thử đều hợp lệ.

Nếu chỉ mở master với ngày 15/07/N, người kiểm tra sẽ thấy cost element tồn tại. Điều đó không trả lời câu hỏi nó có sử dụng được cho 30/06/N hay không. Cần đặt đúng ngày hoặc khoảng phân tích và kiểm tra điều kiện của nghiệp vụ. Tài liệu ERP về hiển thị hàng loạt cho phép chọn theo khoảng thời gian và có thể đưa vào các cost element có hiệu lực giao với khoảng chọn; vì vậy, một dòng có trong kết quả cả năm không chứng minh nó hợp lệ cho mọi ngày trong năm. [SAP ERP – Displaying Cost Elements with Collective Processing](https://help.sap.com/docs/SAP_ERP/b42281c1645049a4b07c0ab25ec8b899/920ad553088f4308e10000000a174cb4.html).

Hướng xử lý phải dựa vào thiết kế đã duyệt: phạm vi hiệu lực có bị nhập sai hay nghiệp vụ cần dùng một tài khoản khác? Nếu cần sửa hiệu lực, đánh giá lịch sử và điều kiện thay đổi rồi thực hiện qua quy trình được phép. **Không đổi posting date sang tháng 7 chỉ để vượt lỗi master của nghiệp vụ tháng 6.** Ngày kế toán phải phản ánh quy tắc ghi nhận thực tế.

Một số trường hợp ERP còn có yêu cầu riêng cho các công cụ đối chiếu lịch sử. Ví dụ, tài liệu Processing Cost Elements nêu điều kiện hiệu lực đầu năm khi sử dụng reconciliation ledger và các báo cáo liên quan. Không biến điều kiện của một công cụ cụ thể thành khẳng định rằng mọi master ở mọi nền tảng đều phải bắt đầu ngày 01/01 của mọi năm.

### 5.3. Kiểm tra secondary cost element riêng trong ECC

Giả sử thiết kế ECC cần assessment chi phí dịch vụ nội bộ bằng secondary cost element 942310. Kiểm tra master ở CA31, category thích hợp cho assessment, trạng thái sử dụng và tham chiếu từ chu trình. Không yêu cầu một tài khoản FI tương ứng chỉ vì kinh nghiệm làm S/4HANA cho thấy secondary cost nằm trong chart of accounts.

Tuy vậy, không được hiểu rằng secondary cost element có thể tùy ý sử dụng cho mọi luồng CO. Nếu dùng cho phân bổ hoạt động, cần cost element đúng category và tham chiếu trong activity type hoặc cấu hình nghiệp vụ liên quan. Nếu dùng cho assessment, kiểm tra segment và account/cost element mà chu trình sử dụng. Tên “phân bổ” trong tiếng Việt có thể nói về nhiều cơ chế khác nhau.

Kết quả kiểm tra ECC nên tách thành hai trạng thái:

- **Master hợp lệ cho mục đích đã xác định:** đúng controlling area, category, thời gian và tham chiếu.
- **Nghiệp vụ đã được kiểm chứng:** phép thử tạo ra đúng sender, receiver, amount và cost element.

Trạng thái đầu không tự kéo theo trạng thái sau. Một master đúng vẫn có thể được gán nhầm trong chu trình hoặc dùng sai đối tượng nhận.

## 6. Kiểm tra G/L account tích hợp cost element trong SAP S/4HANA

### 6.1. Đọc đủ các view dữ liệu chủ

Trên S/4HANA, bắt đầu từ ứng dụng hoặc giao dịch G/L master được hỗ trợ trong release. Có thể gặp Manage G/L Account Master Data, Manage Chart of Accounts hoặc FS00 trong các môi trường phù hợp. Không coi danh sách tên này là cam kết mọi ứng dụng đều có trên mọi cách triển khai; quyền, nội dung Fiori và quy trình quản lý thay đổi có thể khác.

Trình tự đọc nên là:

1. Xác nhận chart và account number.
2. Đọc account type, description và các thuộc tính cấp chart có liên quan.
3. Chuyển sang company-code view, kiểm tra tài khoản đã được mở rộng và các điều kiện ghi sổ.
4. Đọc controlling-area view/thuộc tính CO trong đúng phạm vi; đối chiếu category với quy trình.
5. Kiểm tra các thiết lập gán tự động và quy tắc nghiệp vụ đang dẫn xuất đối tượng.
6. Theo dõi tài khoản trong nhóm báo cáo, chu trình, activity type hoặc đối tượng cấu hình sử dụng nó.
7. Thực hiện phép thử phù hợp, rồi đối chiếu line item.

Đối với Primary Costs or Revenue và Secondary Costs, việc dữ liệu chủ được tích hợp không loại bỏ nhu cầu kiểm tra thuộc tính CO. SAP Learning mô tả cost account cần account assignment CO phù hợp khi ghi nhận; đây là lý do phải kiểm tra cả tài khoản lẫn đối tượng trên dòng chứng từ. [SAP Learning – Managing Master Data](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/managing-master-data-2).

### 6.2. Phân biệt thiếu đối tượng với sai account type

Một dòng chi phí bị chặn vì chưa có account assignment CO không có nghĩa category phải đổi. Nếu tài khoản Primary Costs or Revenue/category 01 đúng thiết kế, cần kiểm tra luồng gán đối tượng: người nhập, account assignment của đơn mua, dữ liệu chủ tài sản hoặc vật tư, substitution hay cơ chế automatic account assignment được triển khai.

Ngược lại, nếu tài khoản được thiết kế để đưa chi phí vào CO nhưng đang là Nonoperating Expense or Income, gán thêm một cost center trên màn hình không phải bằng chứng thiết kế đã hoàn tất. Cần xác nhận quyết định nghiệp vụ, account type được duyệt và ảnh hưởng của việc đổi. Không đổi account type chỉ vì báo cáo đang thiếu dòng; khoản đó có thể được thiết kế là FI-only.

Một cơ chế default account assignment như OKB9 có thể được dùng trong các môi trường S/4HANA hỗ trợ. Nó không thay category và không thay chức năng của account type. Giá trị mặc định cũng cần được kiểm tra để tránh gom chi phí của mọi bộ phận vào một cost center kỹ thuật. Tài liệu S/4HANA về thay đổi cấu hình cost element nêu việc dùng OKB9 và việc cost element group tiếp tục tồn tại. [SAP – Removal of Cost Element Accounting Customizing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/f09df73ca61c4c01b71ba09f1fc0bb2e.html?q=JI44&version=2022.000).

### 6.3. Secondary account có trong chart nhưng phải dùng đúng quá trình

Tài khoản 942100 loại Secondary Costs dùng cho assessment không phải là tài khoản thay thế 611100 trên hóa đơn nhà cung cấp. Khi assessment được thực hiện, hệ thống dùng tài khoản secondary theo quy tắc của luồng nội bộ và tạo các dòng sender/receiver. Bên nhận chịu chi phí nội bộ; bên gửi được ghi giảm tương ứng trong phạm vi phép thử.

Có những công cụ cho phép người dùng thực hiện manual cost allocation. Vì vậy, không diễn đạt rằng “secondary cost chỉ có thể được tạo tự động mà người dùng không được nhập thao tác nào”. Điều cần phân biệt là **giao dịch CO được hỗ trợ** với **bút toán FI nhập trực tiếp tùy ý**. Công cụ và category quyết định khả năng sử dụng; không dùng tài khoản secondary để lách yêu cầu chứng từ hoặc đối tượng CO.

Trong S/4HANA, cũng không nói rằng mọi phân bổ nội bộ “không có bất kỳ dòng journal nào”. Các dòng CO có thể được thể hiện trong Universal Journal. Hãy mô tả kết quả nghiệp vụ bằng tài khoản, đối tượng, giá trị và dòng đối ứng; không đưa nguyên kết luận kiến trúc chứng từ ECC vào S/4HANA.

### 6.4. Thay account type/category là thay đổi thiết kế có phụ thuộc

Khi master đã có phát sinh hoặc được dùng trong account determination, chu trình, kế hoạch và báo cáo, không coi account type/category là một nhãn có thể sửa tự do. Khả năng sửa phải qua kiểm tra nhất quán của release và quy trình thay đổi. Những trường hợp bị khóa có thể cần tài khoản mới cùng phương án chuyển đổi được duyệt; không xóa master, đảo toàn bộ chứng từ hoặc sửa dữ liệu kỹ thuật để ép lưu.

Đặc biệt ở Public Edition, nội dung chuẩn, phạm vi tài khoản có thể sửa và phương thức chuyển thay đổi phụ thuộc landscape. FAQ của SAP khuyến nghị không thay account type của các tài khoản được giao sẵn trong chart chuẩn và mô tả các consistency check cho thay đổi. Không lấy hạn chế của một landscape làm quy trình chi tiết cho landscape khác. [SAP – G/L Account Master Data: FAQ, Two-System Landscape](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/87e8b621685f4f8591078b9dc8840b78.html).

Một yêu cầu sửa tốt nên nêu: hiện trạng, hành vi mong đợi, tài khoản và phạm vi chịu ảnh hưởng, các đối tượng tham chiếu, cách thử nghiệm và cách xử lý lịch sử. “Đổi sang P để báo cáo có số” không đủ để đánh giá ảnh hưởng.

## 7. Tổ chức nhóm phải theo mục đích sử dụng

### 7.1. Nhóm cho báo cáo khác nhóm nguồn phân bổ

Giả sử doanh nghiệp có hai nhu cầu:

- Báo cáo người quản lý cost center cần thấy chi phí ban đầu và chi phí nhận phân bổ.
- Chu trình assessment chỉ lấy chi phí dịch vụ đủ điều kiện từ cost center gửi; không lấy lại mọi chi phí đã nhận từ chu trình khác.

Dùng một nhóm duy nhất cho cả hai nhu cầu có thể tạo sai phạm vi. Nhóm báo cáo có thể cần secondary account, trong khi nhóm sender của một chu trình cụ thể chỉ nên gồm các tài khoản đã duyệt. Không tự mở rộng sender group vì muốn biểu đồ báo cáo đầy đủ hơn.

Ví dụ thiết kế giả định:

| Nhóm | Thành phần được liệt kê rõ | Mục đích |
|---|---|---|
| ZRPT_OP41 | Nhóm con primary 611100, 611200, 622100 và nhóm con secondary 942100 | Báo cáo chi phí chịu trách nhiệm sau assessment của ca chính |
| ZSND_UT41 | 611100 và 611200 | Chọn chi phí điện/dịch vụ tại cost center gửi của ca chính |
| ZRPT_NATURE41 | 611100, 611200, 622100 | Phân tích chi phí theo bản chất ban đầu với phạm vi báo cáo phù hợp |
| ZTEST_94241 | Chỉ 942100 | Đối chiếu các dòng assessment của phép thử |

Tên nhóm trong ví dụ chỉ là quy ước học tập. Nhóm ZRPT_NATURE41 không “sai” vì chỉ có primary; nó sai mục đích nếu được dùng để khẳng định đã bao quát chi phí nhận assessment ở một receiver.

### 7.2. Kiểm tra phần tử thực tế, không chỉ tên nhóm

Một nhóm tên “Tất cả chi phí” vẫn có thể thiếu tài khoản mới. Một interval 610000–619999 có thể vô tình đưa thêm tài khoản mới được tạo trong tương lai. Ngược lại, nhóm liệt kê từng tài khoản có thể không tự nhận tài khoản mới dù cùng ý nghĩa kinh doanh.

Khi kiểm tra, mở đến các leaf hoặc danh sách đã mở rộng và ghi lại tài khoản thực sự được chọn. Đối chiếu ba tập:

1. Danh sách tài khoản/cost element tồn tại và đủ điều kiện trong phạm vi master.
2. Danh sách mà thiết kế báo cáo hoặc chu trình muốn sử dụng.
3. Danh sách thực tế sau khi mở rộng group, subgroup, interval và điều kiện chọn.

Chênh lệch giữa tập 2 và tập 3 là lỗi phạm vi; chênh lệch giữa tập 1 và tập 2 có thể là master còn thiếu, tài khoản chưa mở rộng hoặc thiết kế chưa được phê duyệt. Không giải quyết cả hai bằng cách thêm tất cả tài khoản vào nhóm.

### 7.3. Nhóm không thay thế mapping nghiệp vụ

Cùng một tài khoản nằm trong hai nhóm không tạo thêm bút toán. Tuy nhiên, nếu người lập báo cáo cộng hai subtotal có phần tử giao nhau, kết quả có thể bị đếm lặp. Cách engine xử lý hierarchy và duplicate phụ thuộc công cụ; phải kiểm tra đầu ra, không khẳng định mọi báo cáo đều tự loại lặp.

Tương tự, thêm tài khoản vào một hierarchy không làm nó được ánh xạ tự động vào mọi báo cáo tài chính, cost component structure, value category hoặc account determination. Đó là các đối tượng phụ thuộc cần kiểm tra theo nơi sử dụng. Phải tìm đúng nơi tiêu thụ nhóm, không sửa một nhóm bất kỳ có tên tương tự.

### 7.4. Khi đổi từ ECC sang S/4HANA

Việc secondary cost element trở thành G/L account làm xuất hiện yêu cầu quản lý chung chart of accounts, nhưng không có nghĩa toàn bộ nhóm cũ đều tự đáp ứng mọi báo cáo mới. Với từng nhóm cần kiểm tra:

- Phạm vi chart/controlling area mà công cụ nhóm sử dụng.
- Mã tài khoản sau chuyển đổi và quy tắc mapping đã duyệt.
- Các phần tử secondary có được bao quát đúng mục đích không.
- Interval cũ có nhận thêm tài khoản ngoài dự kiến không.
- Chu trình hoặc report variant đang dùng đúng nhóm mới hay vẫn tham chiếu nhóm cũ.
- Kết quả thử trên dòng chứng từ và subtotal; không chỉ so số lượng tài khoản trong nhóm.

Nếu một report variant còn chọn riêng nhóm primary, việc master S/4HANA đúng không tự làm variant đó hiển thị assessment. Đây là lỗi liên kết thiết kế với báo cáo, cần sửa đúng đối tượng được quản lý.

## 8. Quy trình kiểm tra từ yêu cầu đến bằng chứng

### Bước 1 — Viết hành vi mong đợi

Thay yêu cầu mơ hồ “kiểm tra cost element” bằng một mệnh đề có thể thử:

> Chi phí điện mua ngoài phải được ghi nhận vào tài khoản primary 611100 tại cost center gửi, sau đó assessment kỳ 06/N dùng tài khoản secondary 942100 cho hai receiver theo tỷ lệ đã duyệt. Báo cáo trách nhiệm sau phân bổ phải hiển thị cả dòng ban đầu và các dòng nội bộ trong đúng phạm vi.

Yêu cầu này định hướng việc đọc account type, category, group và chứng từ. Nếu chỉ cần hiển thị chi phí trước phân bổ, tiêu chí sẽ khác.

### Bước 2 — Khóa phạm vi so sánh

Ghi company code, controlling area, chart, posting date/kỳ, actual/plan, ledger, currency và đối tượng. Khi mở hai màn hình, đối chiếu cùng khóa. Nếu một màn hình hiển thị company-code currency và màn hình kia controlling-area currency, không lấy sai số tiền do tiền tệ làm bằng chứng master không nhất quán.

### Bước 3 — Đọc master theo đúng nền tảng

ECC: kiểm tra G/L tương ứng và cost element riêng, nhất là primary element, category và hiệu lực.

S/4HANA: kiểm tra account type và các view G/L có liên quan, category ở đúng phạm vi, company-code extension và điều kiện sử dụng. Không bắt đầu bằng yêu cầu tạo cost element riêng.

### Bước 4 — Lần theo nơi sử dụng

Chỉ đọc master chưa đủ để biết tài khoản được chọn từ đâu. Với chi phí mua hàng, kiểm tra account assignment/account determination phù hợp loại nghiệp vụ; với assessment, kiểm tra account và sender group ở segment; với activity allocation, kiểm tra activity type và allocation account liên quan. Chỉ kiểm tra các nơi sử dụng thuộc phạm vi yêu cầu, không mở rộng thành một cuộc rà soát toàn bộ cấu hình.

### Bước 5 — Chạy phép thử nhỏ có kiểm soát

Dùng dữ liệu kiểm thử được phép. Nếu hệ thống có chức năng simulate/test run phù hợp, sử dụng để xem lỗi và kết quả dự kiến trước khi thực hiện actual posting. Test run không thay thế bằng chứng của actual run khi yêu cầu là kiểm chứng ghi sổ. Ghi rõ chế độ đã chạy và số tham chiếu.

Không chạy lại actual allocation chỉ vì chưa thấy dữ liệu ngay trên báo cáo. Kiểm tra trạng thái run, kỳ và chứng từ đã sinh. Một lần chạy lặp có thể làm kết quả sai ngay cả khi tổng toàn phạm vi vẫn cân.

### Bước 6 — Đối chiếu dòng và tổng theo mục đích

Đọc tài khoản, sender, receiver, giá trị, ngày, kỳ và reference. Tính ít nhất hai phép kiểm: giá trị phân bổ theo từng đối tượng và tổng thuần trong phạm vi kín. Tổng thuần đúng là điều kiện cần, chưa đủ. Sai receiver hoặc chạy trùng vẫn có thể có sender credit cân receiver debit.

### Bước 7 — Kết luận theo loại lỗi và phạm vi đã thử

Kết luận cần phân biệt:

| Loại phát hiện | Ví dụ | Hướng sửa đúng lớp |
|---|---|---|
| Master account/cost element | Sai account type hoặc category so với thiết kế | Quy trình thay đổi master và phụ thuộc |
| Phạm vi tổ chức/hiệu lực | Thiếu company-code view hoặc sai ngày trong ECC | Mở rộng/sửa hiệu lực có đánh giá ảnh hưởng |
| Account assignment | Chi phí vào sai cost center/order | Nguồn dẫn xuất và xử lý chứng từ theo nghiệp vụ |
| Tham chiếu cấu hình | Chu trình dùng nhầm assessment account | Segment/chu trình hoặc dữ liệu chủ nơi sử dụng |
| Phạm vi nhóm | Thiếu secondary account trong nhóm báo cáo receiver | Nhóm/report variant đúng mục đích |
| Điều kiện báo cáo | Sai kỳ, currency, ledger, actual/plan | Điều kiện chọn và cách đối chiếu |
| Dữ liệu lịch sử | Master đã sửa nhưng chứng từ cũ vẫn sai/thiếu | Phương án xử lý lịch sử riêng, có kiểm chứng |

Không kết luận “đã sửa xong CO” khi mới chỉnh nhóm báo cáo. Cũng không yêu cầu đảo chứng từ đúng chỉ để sửa một điều kiện lọc sai.

## 9. Ca chính S/4HANA: chi phí ban đầu và assessment

### 9.1. Đề bài và giả định

Doanh nghiệp giả định dùng hệ thống kiểm thử S410, chart ZC41, company code 4101 và controlling area CA41. Phép thử thuộc kỳ 06/N, tất cả số tiền ở bảng sau tính bằng **triệu VND**. Chỉ xét actual trong ledger và currency đã thống nhất. Không có thuế, chênh lệch tỷ giá, liên công ty, làm tròn hoặc luồng chi phí khác trong ca.

| Mã | Mục đích | Account type/category mong đợi |
|---|---|---|
| 611100 | Điện năng mua ngoài | Primary Costs or Revenue / 01 |
| 611200 | Bảo trì mua ngoài | Primary Costs or Revenue / 01 |
| 622100 | Lương trực tiếp của bộ phận sản xuất | Primary Costs or Revenue / 01 |
| 942100 | Assessment dịch vụ tiện ích | Secondary Costs / 42 |
| CC-UT41 | Cost center dịch vụ tiện ích, sender | Nhận chi phí ban đầu và gửi assessment |
| CC-PR41 | Cost center sản xuất, receiver 1 | Nhận 60% chi phí được assessment |
| CC-QC41 | Cost center kiểm tra chất lượng, receiver 2 | Nhận 40% chi phí được assessment |

942100 không phải tài khoản phải trả nhà cung cấp. Tài khoản đối ứng phải trả hoặc clearing của chứng từ nguồn được kiểm tra theo quy trình nguồn, nhưng không nằm trong tổng chi phí CO được tính ở đây.

| Nghiệp vụ giả định | Tài khoản chi phí | Cost center | Giá trị Nợ |
|---|---|---|---:|
| INV-UT41: điện mua ngoài | 611100 | CC-UT41 | 60 |
| INV-MT41: bảo trì mua ngoài | 611200 | CC-UT41 | 30 |
| PAY-PR41: chi phí lương đã ghi nhận | 622100 | CC-PR41 | 40 |
| Tổng chi phí ban đầu | | | **130** |

Chu trình assessment AS-UT41 phải lấy đúng 90 triệu ở CC-UT41 trên 611100 và 611200, phân bổ toàn bộ theo tỷ lệ 60%/40%. Nhóm nguồn ZSND_UT41 chỉ gồm hai tài khoản đó. Trong ca này không có phân bổ ngược, nhiều vòng lặp hay chi phí cần giữ lại ở sender.

Trước khi xem lời giải, hãy xác định:

1. Dữ liệu chủ nào phải đọc trước khi thử hóa đơn và assessment?
2. Các dòng nội bộ phải dùng tài khoản nào, với giá trị bao nhiêu?
3. Sau assessment, mỗi cost center có tổng chi phí thuần bao nhiêu?
4. Tại sao một báo cáo chỉ chọn primary account có thể gây hiểu sai trách nhiệm chi phí sau phân bổ?
5. Nếu tổng toàn phạm vi vẫn bằng 130, đã đủ chứng minh chu trình đúng chưa?

### 9.2. Kiểm tra trước giao dịch

Với 611100, 611200 và 622100, đọc account type, category và company-code view trong phạm vi đã nêu. Với 942100, kiểm tra Secondary Costs/category 42. Sau đó đọc trạng thái và phạm vi của ba cost center; kiểm tra cách gán cost center trên từng chứng từ nguồn.

Đọc AS-UT41 ở đúng kỳ và chế độ actual: sender CC-UT41, sender group ZSND_UT41, assessment account 942100, receivers và tỷ lệ 60%/40%. Tổng tỷ lệ phải bằng 100% theo giả định ca. Không chỉ nhìn tên “Tiện ích” rồi tin rằng chu trình lấy đúng tài khoản.

Nhóm báo cáo sau phân bổ ZRPT_OP41 phải bao gồm 611100, 611200, 622100 và 942100. Nhóm không tạo phân bổ; nó giúp báo cáo hiển thị đủ các dòng đã ghi sổ. Nếu nhóm dùng interval, mở rộng interval để xác nhận danh sách thực tế.

### 9.3. Kết quả trước assessment

Sau ba nghiệp vụ nguồn:

| Cost center | 611100 | 611200 | 622100 | 942100 | Chi phí thuần |
|---|---:|---:|---:|---:|---:|
| CC-UT41 | 60 | 30 | 0 | 0 | 90 |
| CC-PR41 | 0 | 0 | 40 | 0 | 40 |
| CC-QC41 | 0 | 0 | 0 | 0 | 0 |
| Tổng | 60 | 30 | 40 | 0 | **130** |

Dùng quy ước chi phí Nợ là dương, ghi giảm chi phí Có là âm. Quy ước hiển thị của báo cáo thực tế có thể khác; cần đọc nhãn và thiết lập trước khi tính.

Nếu 60 triệu điện vào CC-PR41 thay vì CC-UT41, tổng vẫn 130 nhưng AS-UT41 sẽ không lấy đúng nguồn dự kiến. Đây là lỗi account assignment hoặc nguồn dữ liệu, chưa phải bằng chứng category 01 sai.

### 9.4. Tính assessment và kiểm tra dòng đối ứng

```text
Nguồn đủ điều kiện = 60 + 30 = 90 triệu VND
CC-PR41 nhận      = 90 × 60% = 54 triệu VND
CC-QC41 nhận      = 90 × 40% = 36 triệu VND
Sender được giảm = 54 + 36 = 90 triệu VND
```

Bảng sau diễn giải tác động CO; đây không phải mẫu nhập bút toán FI thủ công:

| Vai trò dòng | Tài khoản | Cost center | Giá trị chi phí |
|---|---|---|---:|
| Ghi giảm sender | 942100 | CC-UT41 | −90 |
| Ghi tăng receiver 1 | 942100 | CC-PR41 | +54 |
| Ghi tăng receiver 2 | 942100 | CC-QC41 | +36 |
| Tổng thuần luồng nội bộ | 942100 | Toàn bộ ba đối tượng | **0** |

Không ghi thêm một hóa đơn 90 triệu cho công ty để thể hiện assessment. Nguồn kinh tế 90 triệu đã được ghi nhận ở hai chứng từ ban đầu. Assessment đổi nơi chịu phí trong phạm vi ca, không tạo thêm chi phí mua ngoài.

| Cost center | Primary ban đầu | Secondary thuần | Chi phí thuần sau assessment |
|---|---:|---:|---:|
| CC-UT41 | 90 | −90 | **0** |
| CC-PR41 | 40 | +54 | **94** |
| CC-QC41 | 0 | +36 | **36** |
| Tổng | 130 | 0 | **130** |

Bốn kiểm soát phải đồng thời đúng:

- Nguồn lấy ra là 90 triệu trên đúng sender và hai tài khoản đủ điều kiện.
- Debit receiver là 54 và 36 triệu, đúng tỷ lệ đã duyệt.
- Sender được credit 90 triệu trên tài khoản assessment.
- Tổng thuần phạm vi kín vẫn là 130 triệu; riêng secondary có tổng thuần 0.

### 9.5. Nhóm báo cáo thiếu secondary account

Nếu báo cáo cost center sau assessment chỉ chọn nhóm primary gồm 611100, 611200, 622100, nó hiển thị CC-UT41 là 90, CC-PR41 là 40 và CC-QC41 là 0. Các số này phản ánh dòng primary được chọn, nhưng không phải trách nhiệm chi phí thuần sau assessment.

Nếu nhóm đúng mục đích bao gồm 942100, kết quả là 0, 94 và 36. Chênh lệch không tự chứng minh một báo cáo đọc sai cơ sở dữ liệu; cần xem câu hỏi quản trị mà bộ lọc đang trả lời.

Không cộng “tổng primary 130” với “debit secondary của hai receiver 90” để kết luận tổng công ty là 220. Phép cộng đó bỏ qua credit −90 ở sender. Nếu chỉ xem chi phí bên nhận, hãy gọi đó là phạm vi receiver và không dùng nó làm tổng chi phí mua ngoài của công ty.

### 9.6. Tổng đúng vẫn có thể phân bổ sai

Nếu nhập nhầm tỷ lệ thành PR 40% và QC 60%, PR nhận 36, QC nhận 54, sender vẫn giảm 90. Tổng sau phân bổ vẫn 130 nhưng trách nhiệm theo đề bài sai: PR phải là 94 nhưng thành 76, QC phải là 36 nhưng thành 54.

Nếu người dùng chạy lại actual allocation tạo thêm đúng bộ dòng cũ, trong khi ca yêu cầu một lần và không có cơ chế loại trùng ở phép thử, secondary có thể thành sender −180, PR +108, QC +72. Cộng primary sẽ cho sender −90, PR 148, QC 72. Tổng vẫn 130. Phải kiểm tra run/reference, số lần ghi và từng dòng đối tượng; tổng toàn công ty không phát hiện đủ lỗi chạy lặp.

Chi phí âm ở sender trong hệ thống thật có thể có nguyên nhân hợp lệ khác. Trong **giả định riêng của ca**, sender phải về 0, nên −90 là tín hiệu không đạt. Không suy rộng rằng mọi cost center có chi phí âm đều sai.

## 10. Phương án đối chiếu: nếu cùng nguồn được distribution

Đây là **phương án thay thế để so sánh cơ chế**, không chạy thêm sau assessment ở mục 9. Giữ cùng nguồn 60 điện, 30 bảo trì và 40 lương, nhưng thiết kế yêu cầu distribution 60%/40% để receiver giữ bản chất chi phí gốc.

Tài liệu CO của SAP phân biệt distribution sử dụng original cost element, còn assessment sử dụng assessment secondary cost element. Chọn phương pháp phải dựa vào nhu cầu nhận biết bản chất chi phí ở bên nhận và chức năng được hỗ trợ. [SAP CO – Overview: Allocation Methods](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ef0dd153c9684608e10000000a174cb4.html).

| Tài khoản gốc | Sender CC-UT41 | Receiver CC-PR41 | Receiver CC-QC41 | Tổng nội bộ |
|---|---:|---:|---:|---:|
| 611100 | −60 | +36 | +24 | 0 |
| 611200 | −30 | +18 | +12 | 0 |
| Tổng | −90 | +54 | +36 | **0** |

Kết quả thuần theo cost center vẫn là UT 0, PR 94, QC 36. Khác biệt nằm ở **tài khoản biểu diễn chi phí bên nhận**: distribution giữ 611100/611200, assessment thể hiện 942100 trong thiết kế ca.

Khi người dùng nói “phân bổ xong không thấy 942100”, cần đọc dữ liệu run và cấu hình để xác định cơ chế. Nếu run là distribution đúng thiết kế, không có assessment account ở kết quả có thể là điều mong đợi. Đổi category 611100 sang 42 để ép xuất hiện tài khoản phân bổ sẽ phá vai trò chi phí ban đầu.

Không thực hiện cả distribution 90 và assessment 90 từ cùng nguồn chỉ để hai loại tài khoản cùng có số. Nếu cần mô hình nhiều bước, phải thiết kế riêng nguồn mỗi bước, thứ tự, dấu và đối ứng. Phần so sánh này chỉ cho phép chọn một phương án.

## 11. Ca độc lập: phân bổ hoạt động theo giờ

### 11.1. Dữ kiện

Ca B độc lập với mục 9; dùng môi trường kiểm thử S420, company code 4201, controlling area CA42 và chart ZC42. Tất cả giá trị bằng triệu VND, kỳ 07/N. Cost center bảo trì CC-MT42 có 80 triệu chi phí primary. Internal order ORD-42 là receiver hợp lệ. Không có nghiệp vụ khác, thuế, chênh lệch tỷ giá hay làm tròn.

Activity type ACT-M42 dùng đơn vị giờ. Phép thử xác định 500 giờ cho ORD-42 với giá đã được chuẩn bị là 100.000 VND/giờ. Allocation account 943100 có thiết kế Secondary Costs/category 43. Giá là dữ kiện của ca, không phải giá chuẩn hay phương pháp tính giá chung.

### 11.2. Chuỗi dữ liệu cần đọc

1. Activity type ACT-M42 và đơn vị sử dụng.
2. Cost center gửi CC-MT42 và khả năng cung cấp activity type trong kỳ.
3. Allocation account mà nghiệp vụ thực sự sử dụng.
4. Account type/category và phạm vi 943100.
5. Giá, price unit và currency: 100.000 là cho một giờ hay cho một lô đơn vị?
6. Receiver ORD-42, trạng thái ghi nhận và phạm vi tổ chức.
7. Số giờ, dấu, ngày và reference của allocation.

Không áp 500 × 100.000 nếu giá thực tế có price unit 100 giờ hoặc số lượng đang nhập bằng phút. Category đúng không bù được lỗi quy đổi đơn vị.

### 11.3. Kết quả mong đợi

```text
Giá trị hoạt động = 500 giờ × 100.000 VND/giờ
                  = 50.000.000 VND = 50 triệu VND
CC-MT42 sau phân bổ = 80 − 50 = 30 triệu VND
ORD-42 nhận         = 50 triệu VND
Tổng phạm vi kín    = 30 + 50 = 80 triệu VND
```

Diễn giải dòng nội bộ: credit CC-MT42 50 và debit ORD-42 50 dưới tài khoản allocation 943100 theo nghiệp vụ được hỗ trợ. Đối chiếu cả 500 giờ lẫn 50 triệu. Báo cáo chỉ theo cost center gửi thấy 30; không thể dùng 30 để kết luận tổng công ty chỉ phát sinh 30 triệu.

Nếu 943100 là Secondary Costs/category 42, đối chiếu lại thiết kế activity allocation và category. Không sửa bằng cách đổi đơn vị giờ thành “dịch vụ” hay nhập bút toán FI 50 triệu trên secondary account. Nếu master đúng nhưng allocation dùng tài khoản khác, lần về tham chiếu activity type/quy trình theo kỳ.

Thuộc tính activity type có thể có quy tắc thời gian riêng. Tài liệu SAP mô tả allocation cost element là thuộc tính theo năm tài chính trong chức năng được nêu; vì vậy cần đọc đúng khoảng thời gian, không áp trạng thái hiện tại cho mọi kỳ lịch sử. [SAP – Time-Based Fields for Activity Types](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/e008cd7cf8b5483193a185ed19d54b44-3167.html).

## 12. Chẩn đoán từ triệu chứng đến lớp gây lỗi

| Triệu chứng | Kiểm tra trước | Bằng chứng phân biệt | Kết luận cần tránh |
|---|---|---|---|
| ECC không tìm thấy cost element | Controlling area, ngày, quyền | Master đúng key và hiệu lực | Chắc chắn phải tạo G/L mới |
| S/4HANA không có màn hình tạo cost element riêng như ECC | Sản phẩm/release, công cụ G/L | Account type và CO view | Hệ thống thiếu CO |
| Chi phí có trong FI nhưng ngoài báo cáo cost center | Account function, CO object, kỳ, group | Line item và bộ lọc | Mọi khoản FI phải vào cost center |
| Dòng bị yêu cầu đối tượng CO | Account assignment và nguồn dẫn xuất | Tài khoản đúng nhưng đối tượng thiếu/sai | Đổi type để bỏ kiểm tra |
| Assessment không chấp nhận tài khoản | Type/category, segment, phạm vi | Master và tham chiếu run | Đổi tên tài khoản là đủ |
| Receiver không thấy chi phí nhận | Tài khoản kết quả và group | Dòng 942100 có tồn tại không | Report trống nghĩa là run chưa chạy |
| Tổng công ty đúng nhưng bộ phận sai | Sender/receiver, tỷ lệ, số lần chạy | Line item và reference | Tổng cân nghĩa là mọi thứ đúng |
| Sau chuyển đổi, chart có secondary account | Thiết kế S/4HANA, mapping | Secondary Costs và luồng nội bộ | Secondary trong chart là lỗi |
| Sửa master nhưng tháng cũ không đổi | Chứng từ gốc và phương án lịch sử | Thời điểm sửa so với posting | Master tự viết lại chứng từ cũ |
| Không thấy trường category | View, type, quyền, app/release | Đúng view và field control | Sửa group để trường xuất hiện |

### 12.1. Không dùng workaround che lỗi

Các cách sau có thể làm màn hình hết báo lỗi nhưng khiến dữ liệu quản trị sai:

- Đổi sang loại tài khoản không liên quan CO chỉ để khỏi nhập đối tượng.
- Gán mọi chi phí vào một cost center chung mà thiếu quy tắc trách nhiệm.
- Đổi posting date để né hiệu lực master.
- Nhập thêm hóa đơn để tạo chi phí nội bộ vốn phải allocation.
- Chạy lại actual allocation khi chưa xác định lần trước đã ghi sổ chưa.
- Tạo tài khoản chỉ vì không thấy tài khoản trong group đang chọn.
- Sửa bảng kỹ thuật trực tiếp hoặc bỏ consistency check để đổi type/category.

Sửa tại lớp gây lỗi và xử lý chứng từ theo nghiệp vụ được duyệt. Nếu nguyên nhân chỉ là báo cáo thiếu 942100, chỉnh đúng group/variant giải quyết vấn đề hiển thị; không cần tạo lại assessment.

### 12.2. Master hiện tại và lịch sử là hai đầu việc

Phải phân biệt hai tác động:

- Nhóm báo cáo thay đổi có thể làm chứng từ hiện có được chọn hoặc không được chọn trong lần đọc mới.
- Thay master không tự sửa amount, account assignment hoặc tài khoản đã lưu trên mọi chứng từ lịch sử.

Nếu cần chỉnh lịch sử, phải có phương án riêng: xác định tập chứng từ, kỳ, ảnh hưởng tích hợp, cách đảo/ghi lại hoặc correction phù hợp và phép kiểm sau sửa. Không chỉ dẫn đảo hàng loạt khi chưa biết loại chứng từ và các bước tiếp theo.

### 12.3. Quyền hiển thị khác quyền thay đổi

Không có nút Edit không chứng minh tài khoản lỗi. Có quyền tạo tài khoản chưa chắc có quyền sửa chu trình hoặc chạy allocation. Báo cáo kết quả cần tách “không đủ quyền kiểm tra thuộc tính” với “thuộc tính không tồn tại”. Thiếu quyền cần bổ sung bằng chứng từ người có thẩm quyền; không suy đoán trường bị ẩn.

## 13. Bộ bằng chứng đủ để bàn giao kết quả kiểm tra

Một người khác phải có thể tái hiện phạm vi và hiểu vì sao kết luận đúng. Không cần chụp toàn bộ hệ thống; chỉ lưu thông tin liên quan trong hồ sơ kiểm thử được dự án cho phép.

| Mục bằng chứng | Nội dung tối thiểu | Ví dụ trong ca chính |
|---|---|---|
| Phạm vi | Nền tảng, môi trường, chart, company code, controlling area, kỳ | S410 / ZC41 / 4101 / CA41 / 06/N |
| Quyết định thiết kế | Loại chi phí, phương pháp phân bổ, đối tượng và quy tắc nhận | Assessment 90 theo 60%/40% |
| Dữ liệu chủ | Account type/category và các view cần thiết | 611100 primary/01; 942100 secondary/42 |
| Nhóm và tham chiếu | Phần tử thực tế, nơi sử dụng, variant/segment | ZSND_UT41 gồm 611100, 611200 |
| Giao dịch nguồn | Reference, tài khoản, đối tượng, tiền tệ, giá trị | Điện 60; bảo trì 30; lương 40 |
| Run nội bộ | Chế độ test/actual, kỳ, trạng thái, reference | Một actual run AS-UT41 đạt yêu cầu |
| Line item kết quả | Sender/receiver, account, dấu, amount; quantity nếu có | −90 / +54 / +36 dưới 942100 |
| Phép đối chiếu | Tổng nguồn, phân bổ từng receiver và tổng phạm vi kín | 90 nguồn; 0/94/36 sau phân bổ |
| Giới hạn | Các phạm vi chưa thử hoặc quyền còn thiếu | Chưa suy rộng sang company code khác |
| Xử lý thay đổi | Đối tượng sửa, người chịu trách nhiệm và thử lại | Sửa đúng nhóm báo cáo nếu thiếu 942100 |

Không ghi một kết quả test run thành actual posting. Không dùng ảnh master sau khi sửa để chứng minh master ở thời điểm chứng từ cũ được tạo. Nếu cần kết luận lịch sử, phải đọc thay đổi hoặc bằng chứng thời điểm tương ứng theo quyền được cấp.

Ví dụ kết luận đạt:

> Trong phạm vi ca S410 kỳ 06/N, account type/category phù hợp thiết kế; các dòng nguồn tổng 130 triệu và một lần assessment 90 triệu đã được đối chiếu. Tài khoản 942100 có sender credit 90, receiver debit 54 và 36. Báo cáo nhóm ZRPT_OP41 cho UT 0, PR 94, QC 36. Kết luận chỉ áp dụng phạm vi và dữ liệu thử đã ghi rõ.

Ví dụ kết luận chưa đạt:

> Master 942100 hiện có category 42, nhưng chưa có quyền đọc segment AS-UT41 và chưa đối chiếu được actual run. Chưa đủ bằng chứng kết luận phân bổ thành công.

Cách ghi thứ hai hữu ích hơn việc đánh dấu “đúng cấu hình” từ một màn hình. Nó chỉ rõ phần thiếu mà không suy diễn hệ thống hỏng.

## 14. Bài tập thực hành

Các bài dưới đây là **những tình huống độc lập**. Đơn vị tiền ở mỗi bài được ghi rõ. Tự giải trước khi đọc mục 15; không cộng dữ liệu các bài.

### Bài 1 — Nhận định theo nền tảng

Đánh dấu đúng hoặc sai và giải thích ngắn:

1. Trên mọi nền tảng SAP, secondary cost element đều không có G/L account.
2. Trong mô hình ECC, primary cost element cần tài khoản FI tương ứng.
3. Trên S/4HANA, nhóm có tên “Chi phí” tự làm mọi tài khoản trong nhóm trở thành cost element.
4. Account type và cost element category là cùng một trường, chỉ khác ngôn ngữ.
5. Thêm secondary account vào nhóm báo cáo tự sinh bút toán allocation.
6. Khi báo cáo receiver thiếu chi phí nhận assessment, phải kiểm tra line item và nhóm trước khi chạy lại actual allocation.
7. Tổng sender credit bằng receiver debit đủ chứng minh mọi receiver đều đúng.
8. Một dòng chi phí có thể được gán cho internal order hợp lệ thay vì cost center theo thiết kế nghiệp vụ.

### Bài 2 — ECC và ngày hiệu lực

Môi trường ECC E501 có company code 5011, controlling area C501, chart Z501. G/L account 611501 đã có và được phép dùng ở company code này. Primary cost element cùng mã có category 01, hiệu lực 01/08/N–31/12/9999. Nghiệp vụ thực tế cần posting date 31/07/N. Giả định các điều kiện còn lại đã được kiểm tra hợp lệ.

Một người tìm cost element bằng khoảng 01/01/N–31/12/N và thấy nó có trong kết quả, nên kết luận dùng được cho 31/07/N.

Hãy nêu điều sai trong kết luận, phép kiểm tiếp theo và hai việc không nên làm để vượt lỗi.

### Bài 3 — S/4HANA có tài khoản nhưng không đúng chức năng dự kiến

Trong S/4HANA S502, tài khoản 611502 thuộc đúng chart, đã mở rộng cho company code 5021 nhưng đang có account type Nonoperating Expense or Income. Thiết kế được yêu cầu kiểm tra là chi phí điện năng đi vào CO. Báo cáo cost center đang không thấy khoản 20 triệu VND.

Hãy nêu các bằng chứng cần thu thập trước khi đề xuất thay đổi. Vì sao không thể chỉ thêm tài khoản vào cost element group hoặc yêu cầu tạo thêm master bằng quy trình ECC?

### Bài 4 — Tính assessment và nhận ra nhóm thiếu

Trong ca S503, toàn bộ dữ liệu bằng triệu VND, chỉ có hai đối tượng CC-S và CC-R:

- CC-S có 50 trên tài khoản primary A và 30 trên primary B.
- CC-R có 20 primary khác.
- Assessment hợp lệ chuyển toàn bộ 80 từ CC-S sang CC-R bằng tài khoản secondary C/category 42.
- Nhóm G-PRI chỉ có A, B và tài khoản primary của CC-R; nhóm G-FULL có thêm C.

Tính kết quả theo từng cost center nếu chọn G-PRI và G-FULL sau allocation. Tổng chi phí của phạm vi kín là bao nhiêu? Một báo cáo cộng primary 100 với secondary debit 80 để ra 180 đã bỏ sót điều gì?

### Bài 5 — Chọn phương pháp và category

Đối với từng nhu cầu dưới đây, xác định hướng kiểm tra phù hợp:

1. Receiver phải thấy riêng chi phí điện và bảo trì gốc.
2. Receiver nhận một khoản dịch vụ tiện ích tổng hợp qua assessment.
3. Receiver nhận 200 giờ lao động nội bộ theo activity type và giá.
4. Người dùng đưa tài khoản category 43 vào vị trí assessment account và bị chặn.

Không yêu cầu liệt kê toàn bộ cấu hình; chỉ nêu cơ chế, tài khoản/category cần đối chiếu và vì sao tên chung “phân bổ” chưa đủ.

### Bài 6 — Đơn vị giá trong activity allocation

Trong ca S504 độc lập, sender có 100 triệu VND chi phí primary. Phép thử phân bổ 400 giờ cho một order. Giá hợp lệ trong dữ kiện là 6.000.000 VND cho **100 giờ**, allocation account có type/category phù hợp, không có quy đổi hoặc luồng khác.

Tính giá trị phân bổ, chi phí còn lại sender, chi phí receiver và tổng phạm vi kín. Một người nhập kết quả 2.400 triệu VND đã hiểu sai điều gì?

### Bài 7 — Nhóm có interval và phạm vi thay đổi

Trong S505, nhóm báo cáo G-505 đang chọn interval 610000–619999. Tài khoản mới 615500 đã được tạo hợp lệ và có chứng từ thuộc kỳ báo cáo. Nhóm sender của chu trình AS-505 là một nhóm khác, liệt kê riêng 611100 và 611200.

Hãy xác định:

1. Tài khoản mới có nằm trong phạm vi số của nhóm báo cáo không?
2. Có được suy ra rằng chu trình AS-505 cũng lấy 615500 không?
3. Cần đọc thêm điều kiện gì để kết luận báo cáo thực tế sẽ có dòng?
4. Vì sao không nên mở rộng sender group chỉ để báo cáo có số?

### Bài 8 — Tổng cân nhưng đối tượng sai

Trong S506, sender có 120 triệu VND chi phí đủ điều kiện. Thiết kế assessment là R1 nhận 75%, R2 nhận 25%, sender giảm toàn bộ. Kết quả actual đang có sender −120, R1 +60 và R2 +60 trên đúng secondary account.

Hãy tính giá trị mong đợi và chênh lệch của mỗi receiver. Kết quả có cân không, có đạt yêu cầu không? Nêu bộ bằng chứng cần đọc để tìm nguồn sai trước khi thực hiện correction.

## 15. Đáp án để tự đối chiếu

### Đáp án bài 1

1. **Sai.** Kết luận này phù hợp khi nói về secondary cost element riêng trong mô hình ECC; trên S/4HANA secondary costs được biểu diễn bằng G/L account.
2. **Đúng.** Cần đối chiếu G/L account tương ứng, cost element và phạm vi/hiệu lực.
3. **Sai.** Nhóm phục vụ tổ chức/phạm vi chọn; nó không thay account type hay category.
4. **Sai.** Account type xác định chức năng tài khoản theo mô hình S/4HANA; category phân loại khả năng sử dụng CO cụ thể hơn.
5. **Sai.** Nhóm không tạo chứng từ. Chỉ dữ liệu đã ghi nhận và được chọn mới xuất hiện.
6. **Đúng.** Chạy lại actual khi chưa biết trạng thái lần trước có thể tạo kết quả lặp.
7. **Sai.** Tổng cân vẫn có thể chia sai tỷ lệ hoặc chọn sai receiver.
8. **Đúng.** Phải kiểm tra đối tượng hợp lệ theo thiết kế; không mặc định mọi khoản đều cần cost center.

### Đáp án bài 2

Khoảng chọn cả năm có thể chứa cost element chỉ hiệu lực từ tháng 8. Sự có mặt trong danh sách không chứng minh hiệu lực ngày 31/07/N. Cần đọc master theo ngày nghiệp vụ, category và phạm vi C501; xác nhận chính sách hiệu lực được duyệt.

Không đổi posting date tháng 7 sang tháng 8 chỉ để vượt lỗi. Không tạo thêm G/L account cùng mục đích chỉ vì ngày hiệu lực cost element hiện không đáp ứng. Nếu master được nhập sai, xử lý thay đổi theo quy trình và đánh giá lịch sử; nếu thiết kế không cho phép dùng thời điểm đó, cần làm rõ tài khoản/quy trình đúng.

### Đáp án bài 3

Cần đọc thiết kế CO relevance đã duyệt, dòng chứng từ 20 triệu, account type ở chart, company-code view, thuộc tính CO liên quan, account assignment và nguồn dẫn xuất, kỳ/currency/ledger, cùng phần tử nhóm thực tế. Phải biết khoản 20 triệu đã vào đối tượng khác hay chỉ ngoài bộ lọc cost center.

Nếu thiết kế được xác nhận yêu cầu Primary Costs or Revenue, lập yêu cầu sửa đúng phạm vi cùng đánh giá phát sinh và phụ thuộc. Khả năng đổi được hay cần tài khoản khác phụ thuộc kiểm tra của hệ thống và quy trình; không ép sửa type.

Thêm tài khoản vào nhóm chỉ thay phạm vi chọn, không tạo chức năng CO. S/4HANA duy trì cost element tích hợp trong G/L master, nên không yêu cầu một master độc lập theo mô hình ECC để “bù phần thiếu”.

### Đáp án bài 4

| Phạm vi nhóm sau allocation | CC-S | CC-R | Tổng |
|---|---:|---:|---:|
| G-PRI | 80 | 20 | 100 |
| G-FULL | 80 − 80 = **0** | 20 + 80 = **100** | **100** |

Riêng secondary C có sender −80 và receiver +80, tổng thuần 0. Kết quả 180 đã cộng receiver debit 80 nhưng bỏ sender credit −80. Tổng chi phí mua ngoài của phạm vi ca vẫn 100; chi phí thuần receiver là 100, không phải phát sinh thêm 100 mới sau khi đã có nguồn 100.

G-PRI có thể phục vụ phân tích các dòng primary, nhưng không phản ánh trách nhiệm thuần của từng cost center sau assessment này.

### Đáp án bài 5

1. Kiểm tra phương án distribution phù hợp nghiệp vụ vì receiver giữ original accounts/cost elements. Không tạo một assessment account để thay bản chất nguồn nếu thiết kế yêu cầu giữ riêng.
2. Kiểm tra assessment account; ở S/4HANA ca điển hình là Secondary Costs/category 42, cùng sender group, receiver rule và phạm vi.
3. Kiểm tra activity allocation, activity type, allocation account/category 43, số lượng, đơn vị, price unit và giá.
4. Category 43 thuộc mục đích activity allocation, không thể coi là assessment account chỉ vì cùng nhóm secondary. Đọc lại thiết kế và tham chiếu tài khoản; sửa đúng master hoặc vị trí sử dụng theo quy trình, không đổi số giờ hay tên tài khoản để vượt chặn.

Cùng từ “phân bổ” có thể bao hàm giữ tài khoản gốc, gom sang secondary account hoặc định giá hoạt động. Kết quả mong đợi và cấu hình phải phân biệt rõ.

### Đáp án bài 6

```text
Giá mỗi giờ       = 6.000.000 / 100 = 60.000 VND
Giá trị phân bổ   = 400 × 60.000 = 24.000.000 VND = 24 triệu
Sender còn lại    = 100 − 24 = 76 triệu
Receiver nhận     = 24 triệu
Tổng phạm vi kín  = 76 + 24 = 100 triệu
```

2.400 triệu là kết quả lấy 400 × 6.000.000 mà quên giá được cho **100 giờ**, khiến giá trị lớn gấp 100 lần. Dữ liệu category đúng không loại bỏ lỗi đọc price unit. Cần đối chiếu cả quantity, unit, price unit, currency và amount của kết quả.

### Đáp án bài 7

1. 615500 nằm trong interval số 610000–619999.
2. Không. AS-505 tham chiếu một sender group riêng chỉ liệt kê 611100, 611200 theo dữ kiện; nhóm báo cáo không tự thay nội dung chu trình.
3. Cần đọc các điều kiện còn lại: đối tượng/company code, kỳ, actual/plan, ledger, currency, các giới hạn khác và quyền. Có số trong interval mới chứng minh một điều kiện chọn, chưa chứng minh toàn bộ báo cáo có dòng.
4. Sender group quyết định nguồn phân bổ. Sửa nó vì nhu cầu hiển thị có thể làm chu trình lấy thêm chi phí chưa được duyệt. Sửa đúng nhóm báo cáo/variant và giữ mọi thay đổi nguồn allocation theo quyết định thiết kế riêng.

### Đáp án bài 8

```text
R1 mong đợi = 120 × 75% = 90 triệu VND
R2 mong đợi = 120 × 25% = 30 triệu VND

R1 thực tế − mong đợi = 60 − 90 = −30 triệu
R2 thực tế − mong đợi = 60 − 30 = +30 triệu

Tổng nội bộ thực tế = −120 + 60 + 60 = 0
```

Kết quả cân nhưng không đạt tỷ lệ yêu cầu. Cần đọc run actual và reference, segment có hiệu lực, receiver rule và dữ liệu cơ sở nếu tỷ lệ được dẫn xuất, sender scope, các dòng receiver và số lần chạy. Kiểm tra có correction hoặc run khác đang cùng nằm trong báo cáo không.

Sau khi xác định nguyên nhân mới chọn công cụ correction/đảo và chạy lại theo nghiệp vụ được duyệt, có kiểm tra kỳ và chứng từ liên quan. Không bổ sung một bút toán FI vào secondary account để bù riêng 30 triệu mà không xử lý nguồn sai và đối ứng.

## 16. Các câu hỏi chốt khi thực hiện công việc

Trước khi ký kết quả kiểm tra, người thực hiện cần trả lời được các câu hỏi sau bằng bằng chứng trong phạm vi đã giao:

- Đây là mô hình ECC với cost element riêng hay S/4HANA tích hợp G/L account?
- Tài khoản/cost element được dùng để ghi nhận ban đầu, assessment hay activity allocation?
- Đã đọc đúng chart, company code, controlling area và thời điểm chưa?
- Account type/category và đối tượng CO có phù hợp mục đích đã duyệt không?
- Group đang phục vụ báo cáo hay chọn nguồn allocation; phần tử thực tế là gì?
- Chứng từ kết quả có đúng account, sender, receiver, quantity, dấu và amount không?
- Tổng nguồn, kết quả từng đối tượng và tổng thuần phạm vi kín có đồng thời đúng không?
- Kết luận đang nói về master hiện tại, chứng từ thử hay dữ liệu lịch sử; phần nào còn chưa đủ bằng chứng?

Mục tiêu của việc tổ chức cost element/G/L account là làm cho dòng giá trị có thể giải thích và kiểm chứng. Một bộ master chỉ hoàn tất về nghiệp vụ khi nó hỗ trợ đúng quy trình, đúng nơi chịu phí và đúng cách đọc kết quả trong phạm vi đã được kiểm tra.
