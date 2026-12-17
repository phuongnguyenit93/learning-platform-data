# Thiết kế cost center hierarchy và trách nhiệm quản lý chi phí

## 1. Kết quả thiết kế cần đạt

Cost center hierarchy không chỉ là một sơ đồ phòng ban. Nó phải giúp trả lời: chi phí phát sinh ở đâu, ai chịu trách nhiệm giải thích, tổng hợp lên cấp nào và bộ phận nhận dịch vụ nội bộ phải chịu phần nào.

Một cây đẹp nhưng thiếu cost center, lặp cùng chi phí ở hai nhánh hoặc không xác định được người quản lý sẽ làm báo cáo khó tin cậy. Ngược lại, tạo cost center cho mọi người, dự án và loại chi phí có thể làm dữ liệu chủ quá phức tạp, trong khi trách nhiệm vẫn không rõ.

Trong phạm vi SAP Functional, bài học giúp bạn:

- Chọn mức chi tiết cost center gắn với trách nhiệm ổn định và dữ liệu có thể ghi nhận.
- Thiết kế standard hierarchy bao phủ các cost center trong controlling area.
- Tách cây trách nhiệm chính với nhóm hoặc hierarchy phục vụ góc nhìn bổ sung.
- Nối người chịu trách nhiệm, dữ liệu chủ, quyền hệ thống và quy trình phê duyệt đúng vai trò.
- Kiểm tổng chi phí trước/sau phân bổ, thời gian hiệu lực và tác động khi tái tổ chức.

Bài tập trung FI/CO và Cost Center Accounting, liên kết MM, FI-AP, FI-AA, hoạt động nội bộ và phân bổ chi phí. Bài không thay thế thiết kế toàn bộ cơ cấu pháp nhân, profit center, product costing hay quy trình nhân sự.

Các mã controlling area, company code, hierarchy, cost center và tài khoản trong ví dụ là dữ liệu học tập. Không coi chúng là mã chuẩn phải tạo trong mọi hệ thống.

## 2. Cost center là vùng trách nhiệm, không phải mọi chiều phân tích

### 2.1. Đơn vị nào nên được biểu diễn bằng cost center?

Cost center là đối tượng nhận và theo dõi chi phí theo vùng trách nhiệm. Các bộ phận như sản xuất, bán hàng, tài chính hoặc IT có thể được biểu diễn bằng một hay nhiều cost center tùy cách quản lý.

SAP giải thích việc dùng cost center để theo dõi nơi phát sinh chi phí và người quản lý trong [Explaining the Purpose of Cost Center Accounting](https://learning.sap.com/courses/overhead-cost-controlling-basics/explaining-the-purpose-of-cost-center-accounting_a8a99321-8303-4efa-8117-cc8f1927d63a).

Một cost center hợp lý thường có các yếu tố:

- Phạm vi hoạt động và loại chi phí cần giải thích rõ.
- Một đầu mối chịu trách nhiệm quản lý trong một khoảng hiệu lực.
- Cách nhận diện khi nhập chứng từ hoặc khi phân bổ từ nguồn khác.
- Nhu cầu lập kế hoạch, so actual và theo dõi chênh lệch đủ đáng kể.
- Tính ổn định phù hợp với quy trình vận hành.

Không phải cost center nào cũng là một phòng ban trên sơ đồ nhân sự. Có thể có cost center thu gom điện, nhà ăn hoặc dịch vụ dùng chung để phân bổ theo căn cứ phù hợp. Đối tượng đó vẫn phải có mục đích và người quản lý, không trở thành nơi “để tạm” không ai xử lý.

### 2.2. Khi nào không nên tạo thêm cost center?

| Nhu cầu | Câu hỏi trước khi tạo cost center | Hướng xem xét |
|---|---|---|
| Theo dõi một chiến dịch ngắn hạn | Có phải vùng trách nhiệm lâu dài không? | Internal order, project/WBS hoặc chiều khác phù hợp edition |
| Tách điện với lương trong cùng phòng | Có khác người quản lý/vùng trách nhiệm không? | Account/cost element phân biệt bản chất chi |
| Phân tích theo địa điểm | Có cần quản lý chi phí độc lập tại địa điểm không? | Thuộc tính, nhóm/hierarchy bổ sung hoặc cost center riêng nếu có căn cứ |
| Theo dõi từng nhân viên | Có cần một vùng trách nhiệm riêng cho mỗi người không? | Nguồn HR/chi tiết nghiệp vụ và quyền dữ liệu phù hợp |
| Theo sản phẩm hoặc khách hàng | Đây là nơi phát sinh overhead hay đối tượng lợi nhuận/sản phẩm? | Chiều/đối tượng quản trị khác |
| Đổi người quản lý | Bản chất đơn vị có thay đổi không? | Thay trường/trách nhiệm theo hiệu lực, không tự tạo mã mới |
| Mỗi khoản chi cần một tên riêng | Có chỉ là bản chất chi phí không? | Dùng G/L/cost element và reference |

Bảng này định hướng thiết kế, không khẳng định mọi edition hỗ trợ cùng một tập đối tượng hoặc cùng workflow. Chọn theo nghiệp vụ và phạm vi triển khai thực tế.

### 2.3. Cost center, profit center và functional area

| Đối tượng/thuộc tính | Vai trò chính trong bài | Không nên dùng thay cho |
|---|---|---|
| Cost center | Nơi tập hợp và giải thích chi phí theo trách nhiệm | Mọi dự án hoặc mọi bản chất chi |
| Profit center | Góc nhìn trách nhiệm kết quả theo thiết kế doanh nghiệp | Người duyệt chi phí tự động |
| Functional area | Phân loại chức năng, ví dụ sản xuất hoặc quản trị | Toàn bộ cây quản lý cost center |
| G/L account/cost element | Bản chất chi phí và nghiệp vụ ghi sổ | Vùng trách nhiệm |
| Internal order/WBS | Đối tượng theo dõi hoạt động/dự án theo phạm vi dùng | Một phòng ban ổn định trong mọi trường hợp |
| Company code | Đơn vị kế toán pháp nhân | Một nhánh tùy ý trên cây báo cáo |
| Hierarchy node | Nhóm/tổng hợp các cost center | Một cost center nhận hạch toán |

Một chứng từ có cost center và profit center không có nghĩa chi phí được phát sinh hai lần. Chúng có thể là hai chiều của cùng dòng kế toán. Việc cộng hai báo cáo theo hai chiều như hai tập độc lập mới tạo lỗi đếm đôi.

## 3. Standard hierarchy: cây bao phủ trách nhiệm chính

### 3.1. Phạm vi controlling area

Controlling area là phạm vi tổ chức trung tâm cho cost accounting. Một controlling area có thể chứa một hoặc nhiều company codes theo cấu hình phù hợp; không coi mọi cây cost center chỉ thuộc đúng một company code.

SAP mô tả quan hệ company code và controlling area trong [Company Codes and Controlling Areas, SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/6a49d1604ffc4b908f9f78fba3824187/4f46d953189a424de10000000a174cb4.html?version=6.06.33).

Mỗi cost center phải có controlling area và company code đúng trong dữ liệu chủ theo phạm vi thời gian/cấu hình áp dụng. Việc đặt nó dưới một nút có tên “C100” không thay cho trường company code thật.

Nếu controlling area dùng chung nhiều company codes, cần kiểm các điều kiện cấu hình nền và các quy tắc giao dịch liên công ty. Cây báo cáo xuyên công ty không tự cấp quyền hạch toán hoặc làm mọi phân bổ liên công ty trở nên hợp lệ.

### 3.2. Bao phủ toàn bộ nhưng không cộng trùng

Standard hierarchy tổ chức toàn bộ cost centers của controlling area theo cây. Tài liệu [Standard Hierarchy, SAP ERP Cost Center Accounting](https://help.sap.com/docs/SAP_ERP_SPV/b42281c1645049a4b07c0ab25ec8b899/24d4d253913e4608e10000000a174cb4.html) nêu mục đích tổng hợp theo vùng quyết định/trách nhiệm.

Trong thiết kế trách nhiệm chính, mỗi cost center cần một vị trí rõ tại thời điểm/phạm vi dùng. Không đặt cùng cost center vào hai nhánh chính như hai đơn vị độc lập để hai người cùng “sở hữu” 100% số tiền.

Một nút cha là tổng của các cost center bên dưới theo định nghĩa báo cáo. Nó không tự có số dư để hạch toán. Nếu phòng tài chính cần nhận chi phí riêng, phải có cost center tài chính thực sự dưới nhánh, không chỉ một nút tên “Finance”.

### 3.3. Không bắt buộc sao chép nguyên sơ đồ HR

Cơ cấu HR phục vụ quan hệ nhân sự; hierarchy cost center phục vụ trách nhiệm chi phí. Hai cấu trúc có liên hệ nhưng không nhất thiết giống toàn bộ.

Ví dụ, giám đốc nhà máy có nhiều tổ ca làm việc. Nếu các tổ không có kế hoạch, người giải thích hoặc nguồn chi phí riêng, tạo một cost center cho mỗi ca có thể không đem lại giá trị. Ngược lại, hai dây chuyền cùng báo cáo cho một quản đốc nhưng có tiêu hao, công suất và trách nhiệm vận hành khác nhau có thể cần hai cost centers.

Khi có quản lý ma trận, dùng standard hierarchy cho trách nhiệm chính và một góc nhìn bổ sung cho chức năng/dự án phù hợp. Không ép một cost center vào hai đường roll-up chính rồi cộng cả hai.

### 3.4. Standard hierarchy không có một tên chuẩn áp cho mọi hệ thống

Public Edition thay đổi mô hình mặc định từ release 2502 tùy hệ thống đã có cost centers cũ hay chưa. Tài liệu 2608 mô tả trường hợp mới dùng global hierarchy với top node 1, trong khi hệ thống có dữ liệu cũ có thể tiếp tục standard hierarchy 0001 dựa trên nhóm cũ. Xem [Cost Center Standard Hierarchy, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/9f30f367b33541f29ccd8cfe0f8d813a.html).

Vì vậy, không bắt đầu bằng lệnh “tạo OKEON/0001” cho mọi edition. Trước hết xác định mô hình hierarchy của hệ thống và nơi được phép bảo trì.

Với on-premise/private hoặc hệ thống legacy, standard hierarchy và các set-based groups có cách quản lý riêng. Khi có Enterprise Organization đặc thù, cần đọc quy trình áp dụng, không sửa trực tiếp một cấu trúc được sinh từ cơ chế khác.

## 4. Nhóm và hierarchy bổ sung: nhiều góc nhìn của cùng dữ liệu

### 4.1. Góc nhìn bổ sung giải quyết nhu cầu nào?

Một cost center IT có thể thuộc nhánh trách nhiệm “Dịch vụ dùng chung”, đồng thời được đưa vào góc nhìn phân tích “Chuyển đổi số”. Không cần tạo bản sao cost center IT chỉ để phục vụ góc nhìn thứ hai.

| Góc nhìn | Trục tổng hợp | Câu hỏi |
|---|---|---|
| Standard hierarchy | Trách nhiệm quản lý chính | Ai giải thích chi phí và roll-up lên ai? |
| Theo địa điểm | Nhà máy/văn phòng/khu vực | Chi phí phát sinh ở đâu? |
| Theo chức năng | IT, sản xuất, bán hàng... | Mức chi theo hoạt động chức năng? |
| Nhóm phục vụ phân bổ | Sender/receiver được chọn theo quy tắc | Các đối tượng nào tham gia cycle? |
| Nhóm báo cáo chuyên đề | Tập cost centers có tiêu chí riêng | Chi phí của phạm vi đó là bao nhiêu? |

Một hierarchy/nhóm có thể được dùng bởi report hoặc allocation nếu tương thích, nhưng việc đưa cost center vào nhóm không tự thực hiện phân bổ chi phí.

### 4.2. Chú ý các nhóm giao nhau

Nếu nhóm “Dịch vụ dùng chung” có IT 150 và Facilities 100, còn nhóm “Chuyển đổi số” cũng có IT 150, cộng tổng hai nhóm sẽ đếm IT hai lần.

Khi báo cáo cần tổng công ty, dùng một tập không giao nhau hoặc tính trên tập cost centers duy nhất. Khi chỉ so các góc nhìn, trình bày chúng là các lát cắt khác nhau và không cộng ngang.

Không tự giả định engine báo cáo nào cũng xử lý lặp theo cùng cách. Kiểm danh sách thành viên, loại hierarchy và cách report/consumer tính tổng.

### 4.3. Set-based groups, global và flexible hierarchies

SAP có nhiều công cụ với khả năng tiêu thụ khác nhau. [Set-Based Groups versus Global Hierarchies, on-premise 2025 FPS02](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/c8de66216fde46cfb0e77199a2de504e.html) phân biệt việc tạo runtime/report relevance cho nhóm cũ với kích hoạt global hierarchies, cùng điều kiện tái sử dụng trong app tương thích.

Public Edition 2608 đánh dấu Manage Cost Center Groups là deprecated và nêu Manage Global Hierarchies là hướng kế tiếp. Xem [Manage Cost Center Groups (Deprecated)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/ec918754d7cbe65ee10000000a44176d.html).

Không coi import một nhóm sang hierarchy khác là đồng bộ hai chiều vĩnh viễn. Cần biết đó là sao chép hay migration và nơi nào tiếp tục là nguồn bảo trì.

Các hierarchy tạo theo thuộc tính bằng Manage Flexible Hierarchies cũng không mặc nhiên dùng được cho mọi allocation. SAP nêu giới hạn với Universal Allocation tại [Manage Flexible Hierarchies, on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/90554a0c9c424c328a024277d5c817f9.html). Phải kiểm consumer cụ thể trước khi chọn công cụ chỉ vì dễ dựng cây.

## 5. Tiêu chí tách hoặc gộp cost center

### 5.1. Tách khi sự khác biệt có thể quản lý và đo được

Một yêu cầu tách cần chỉ ra ai quản lý phần mới, khoản chi nào chuyển sang, nguồn chứng từ nhận diện thế nào và báo cáo nào sẽ được cải thiện.

Ví dụ: IT Infrastructure và IT Applications có người phụ trách, hợp đồng, cách lập kế hoạch và tiêu thức phân bổ khác nhau. Nếu đủ dữ liệu và giá trị đáng kể, tách có thể giúp giải thích tốt hơn.

Ngược lại, tách cost center chỉ để mã trông giống cấu trúc HR mới nhưng mọi chi phí vẫn nhập vào một mã cũ sẽ tạo dữ liệu trống và một cảm giác kiểm soát giả.

### 5.2. Gộp khi không còn trách nhiệm hoặc nhu cầu riêng

Có thể xem xét gộp khi hai vùng không có người quản lý/nguồn dữ liệu hoặc quyết định chi phí riêng. Tuy nhiên, việc gộp cần đánh giá lịch sử, plan/budget, allocations, asset/work center hoặc các đối tượng liên quan.

Không xóa mã có dữ liệu để thay bằng một mã mới rồi mất khả năng so sánh. Có thể cần khóa dùng cho nghiệp vụ tương lai, ngày hiệu lực và mapping chuyển tiếp theo chức năng được hỗ trợ.

### 5.3. Bảng quyết định thực hành

| Tiêu chí | Câu hỏi cần có câu trả lời |
|---|---|
| Trách nhiệm | Ai giải thích actual và thực hiện hành động? |
| Kiểm soát | Người đó có kiểm soát chi trực tiếp, giá, khối lượng hay chỉ tiêu thụ dịch vụ? |
| Nguồn ghi nhận | Chứng từ có thể gán đúng mã ngay từ đầu hoặc phân bổ có căn cứ không? |
| Kế hoạch | Có nhu cầu plan/activity/budget riêng không? |
| Quy mô | Giá trị/độ khác biệt đủ để quản lý riêng không? |
| Ổn định | Mã có tồn tại đủ lâu để vận hành và so sánh không? |
| Phụ thuộc | Mã đang được dùng ở PO, asset, work center, HR, cycle hoặc workflow nào? |
| Lịch sử | Báo cáo trước/sau thay đổi có còn so sánh được không? |

Không có một ngưỡng số nhân viên hoặc số tiền chuẩn của SAP quyết định phải tạo cost center. Đây là quyết định thiết kế của doanh nghiệp dựa trên trách nhiệm và dữ liệu.

## 6. Trách nhiệm quản lý: tách chủ chi phí, người nhận dịch vụ và người duyệt

### 6.1. Một cost center cần đầu mối chịu trách nhiệm rõ

Trong thiết kế quản trị, mỗi cost center cần một đầu mối chịu trách nhiệm chính tại một thời điểm. Người đó xác nhận kế hoạch, giải thích actual, kiểm khoản gán sai và theo dõi hành động trong phạm vi được giao.

Có thể có người thay thế và nhiều chuyên gia hỗ trợ, nhưng không để hai bộ phận đều cho rằng bên kia chịu trách nhiệm cuối cùng.

| Vai trò | Trách nhiệm điển hình | Bằng chứng bàn giao |
|---|---|---|
| Cost center manager | Kế hoạch, giải thích chênh lệch, hành động kiểm soát | Xác nhận kỳ, giải thích và việc tiếp theo |
| Chủ dịch vụ dùng chung | Giá trị chi phí nguồn, chất lượng dịch vụ và dữ liệu phân bổ | Chi phí IT/Facilities, driver và lý do thay đổi |
| Bộ phận sử dụng dịch vụ | Nhu cầu/khối lượng sử dụng và kiểm phần nhận | Xác nhận headcount, số user, diện tích hoặc tiêu thức khác |
| Controller | Quy tắc phân loại, đối chiếu, allocation và phân tích | Báo cáo nối được với chi tiết, log và cầu nối |
| Master data steward | Tạo/sửa dữ liệu chủ, hiệu lực và chất lượng | Yêu cầu thay đổi, người phê duyệt và change log |
| Người duyệt giao dịch | Phê duyệt PR/PO/invoice hoặc nghiệp vụ theo workflow | Quyết định duyệt và căn cứ theo thẩm quyền |
| Quản trị phân quyền | Quyền xem, ghi, sửa master hoặc chạy chức năng | Business role/restrictions và kết quả kiểm quyền |

Đây là ma trận trách nhiệm đề xuất cho ca học, không khẳng định hệ thống tự có đủ vai trò hoặc tên chức danh như bảng.

### 6.2. Person Responsible và User Responsible không phải mọi loại quyền

Trường tên người chịu trách nhiệm giúp nhận diện đầu mối. Trường user có thể được một workflow hoặc chức năng cụ thể dùng để xác định người nhận tác vụ. Phải kiểm đúng kịch bản, không coi hai trường là dữ liệu đồng nghĩa trong mọi app.

Ví dụ, SAP nêu workflow supplier invoice có thể lấy user chịu trách nhiệm cost center từ trường User Responsible khi cấu hình recipient tương ứng trong [How to Configure the Flexible Workflow for Supplier Invoices](https://help.sap.com/docs/PRODUCT_ID/0e602d466b99490187fcbb30d1dc897c/ff92035b3da94a14a3d2d0faffad564c.html).

Điều đó không có nghĩa cứ điền user là mọi invoice tự gửi người đó duyệt. Cần workflow được kích hoạt, điều kiện khởi chạy, rule người nhận, quyền và tình huống fallback hợp lệ.

Cũng không suy người chịu trách nhiệm được tự động xem/sửa mọi dữ liệu của cost center. Authorization là lớp thiết kế riêng. Không dùng tên trên master làm bằng chứng quyền đã được cấp đúng.

### 6.3. Owner của chi phí phân bổ có trách nhiệm đến đâu?

Người quản lý sản xuất có thể chịu trách nhiệm nhu cầu IT của xưởng nhưng không trực tiếp quyết định mọi giá hợp đồng IT. Người quản lý IT có thể kiểm chi nguồn nhưng không tự quyết định headcount của sales.

Vì vậy, báo cáo cần tách:

- Chi phí trực tiếp do đơn vị phát sinh.
- Chi phí dịch vụ nội bộ nhận phân bổ.
- Credit phân bổ ra ngoài của đơn vị cung cấp.
- Chênh lệch do giá, khối lượng, tiêu thức hoặc thay đổi phạm vi.

Không đánh giá bộ phận IT có “không phát sinh chi phí” chỉ vì net sau phân bổ bằng 0. Owner IT vẫn cần giải thích chi phí nguồn, mức dịch vụ và quy tắc phân bổ.

### 6.4. Nhịp quản lý có thể thực hiện

Một quy trình tháng phù hợp có thể gồm:

1. Trước kỳ: owner xác nhận kế hoạch và driver dự kiến.
2. Trong kỳ: người nhập/người yêu cầu dùng đúng account assignment; xử lý mã thiếu/sai.
3. Trước phân bổ: chủ dịch vụ và đơn vị nhận kiểm dữ liệu driver.
4. Sau phân bổ: controller đối chiếu sender/receiver và tổng.
5. Khi đóng kỳ: owner giải thích chênh lệch trọng yếu và hành động.
6. Khi thay đổi tổ chức: master steward kiểm hiệu lực và dependencies.

Mỗi bước cần có đầu ra rõ. Không yêu cầu một người “chịu trách nhiệm mọi chi phí” mà không cho họ dữ liệu, quyền phù hợp hoặc khả năng phản hồi khoản phân bổ sai.

## 7. Thiết kế hierarchy thực hành cho doanh nghiệp mẫu

### 7.1. Phạm vi

Controlling area K100, company code C100, năm tài chính 2026. Ca số dùng một currency VND, đơn vị triệu VND. Không có liên công ty, tỷ giá hoặc nghiệp vụ ngoài các dữ kiện.

Doanh nghiệp có hai phân xưởng sản xuất, một bộ phận bán hàng, tài chính và hai dịch vụ dùng chung IT/Facilities. Mỗi vùng có người quản lý và nhu cầu kế hoạch riêng.

Hierarchy trách nhiệm chính dùng nhãn minh họa STD_K100. Mã này không phải tên hierarchy bắt buộc của SAP.

~~~
STD_K100 — Trách nhiệm chi phí của K100
  C100 — Công ty C100
    MAN — Sản xuất
      CC_A — Phân xưởng A
      CC_B — Phân xưởng B
    COM — Thương mại
      CC_SALES — Bán hàng
    CORP — Quản trị
      CC_FIN — Tài chính
    SHARED — Dịch vụ dùng chung
      CC_IT — Dịch vụ IT
      CC_FAC — Cơ sở vật chất
~~~

MAN, COM, CORP và SHARED là các nút tổng hợp. Sáu mã CC_ là cost centers thực nhận hạch toán. Không dùng MAN làm account assignment chỉ vì người nhập muốn ghi chung cho “sản xuất”.

### 7.2. Danh mục thiết kế và owner

| Cost center | Phạm vi chi phí | Nhánh chính | Đầu mối quản lý | Ví dụ dữ liệu phân tích |
|---|---|---|---|---|
| CC_A | Overhead phân xưởng A | MAN | Quản đốc A | Chi trực tiếp, dịch vụ nhận, hoạt động |
| CC_B | Overhead phân xưởng B | MAN | Quản đốc B | Chi trực tiếp, dịch vụ nhận, hoạt động |
| CC_SALES | Chi phí bộ phận bán hàng | COM | Trưởng sales | Chi trực tiếp, IT/Facilities nhận |
| CC_FIN | Chi phí tài chính | CORP | Trưởng tài chính | Chi trực tiếp và Facilities nhận |
| CC_IT | Chi phí cung cấp IT nội bộ | SHARED | Trưởng IT | Hợp đồng, dịch vụ, tiêu thức phân bổ |
| CC_FAC | Chi phí cơ sở vật chất chung | SHARED | Trưởng Facilities | Chi phí nguồn, diện tích sử dụng |

Một cost center thu gom chung như CC_FAC cần tiêu chí đưa chi phí vào, owner, thời điểm phân bổ và cách giải thích số dư còn lại. Nó không phải “cost center mặc định cho mọi chứng từ chưa biết”.

Nếu doanh nghiệp cần nơi xử lý ngoại lệ tạm thời, phải có quy tắc giới hạn, owner, thời hạn và báo cáo; không dùng cost center tạm để thay cho trách nhiệm gán đúng nguồn.

### 7.3. Những gì cần đặc tả ngoài cây

| Nhóm dữ liệu | Nội dung cần xác định |
|---|---|
| Nhận dạng | Cost center ID, tên/mô tả, controlling area, company code |
| Hiệu lực | Ngày bắt đầu/kết thúc và các khoảng thay đổi được hỗ trợ |
| Phân loại | Category, functional area, profit center theo thiết kế |
| Trách nhiệm | Tên owner, user liên quan, người thay và rule chuyển giao |
| Kiểm soát | Posting/plan locks phù hợp, quyền và workflow riêng |
| Hierarchy | Node standard, hierarchy/nhóm bổ sung và consumer |
| Kế hoạch | Plan category/version, kỳ, account/cost element và driver |
| Phân bổ | Sender, receiver, cost scope, driver và người xác nhận |
| Dependencies | PO, assets, work centers, HR/integration và báo cáo đang dùng |

Cost center category có thể cung cấp các tham số kiểm soát/defaults liên quan, nhưng không đồng nghĩa một tên category tự quyết định toàn bộ posting behavior. Kiểm dữ liệu thực tế sau khi tạo và các rule được triển khai.

## 8. Ca số: kiểm tổng trách nhiệm trước và sau phân bổ

### 8.1. Dữ kiện actual và plan trước phân bổ

Tháng 6/2026, cùng ledger/phạm vi kế toán và currency đã chọn. Plan và actual dưới đây đều là chi phí trước phân bổ cho sáu cost centers; không có doanh thu, statistical postings, settlement ra đối tượng ngoài tập hoặc biến động khác.

| Cost center | Plan trực tiếp/nguồn | Actual trực tiếp/nguồn | Actual − Plan |
|---|---:|---:|---:|
| CC_A | 280 | 300 | +20 |
| CC_B | 210 | 200 | −10 |
| CC_SALES | 110 | 120 | +10 |
| CC_FIN | 90 | 80 | −10 |
| CC_IT | 140 | 150 | +10 |
| CC_FAC | 100 | 100 | 0 |
| Tổng | 930 | 950 | +20 |

“Trực tiếp/nguồn” ở đây nghĩa là chi phí nằm trên cost center trước các phân bổ của ca, không khẳng định mọi khoản đều là direct cost của sản phẩm.

Theo hierarchy trước phân bổ:

| Nhánh | Plan | Actual |
|---|---:|---:|
| MAN | 490 | 500 |
| COM | 110 | 120 |
| CORP | 90 | 80 |
| SHARED | 240 | 250 |
| C100 | 930 | 950 |

Tổng 950 chỉ bằng tập sáu cost centers trong đề. Trên hệ thống thật, không giả định nó bằng toàn bộ P&L company code: có thể còn chi phí ở orders, projects, sản phẩm hoặc đối tượng khác, cùng khác biệt phạm vi tài khoản.

### 8.2. Rule phân bổ trong ca học

Doanh nghiệp phê duyệt phân bổ toàn bộ IT và Facilities cho các đơn vị nhận theo tỷ lệ sau. Plan và actual dùng cùng tỷ lệ để tách rõ tác động giá trị nguồn trong ví dụ.

| Sender | CC_A | CC_B | CC_SALES | CC_FIN | Tổng tỷ lệ |
|---|---:|---:|---:|---:|---:|
| CC_IT | 60% | 30% | 10% | 0% | 100% |
| CC_FAC | 40% | 30% | 20% | 10% | 100% |

Tỷ lệ là giả định có phê duyệt của ca, không phải tỷ lệ đề xuất cho mọi doanh nghiệp. Khi triển khai thật, cần driver và cách cập nhật phù hợp như số user hoặc diện tích, cùng cơ sở chi phí được phép phân bổ.

Hierarchy chỉ xác định tập/tổng hợp; các tỷ lệ trên thuộc rule/cycle riêng. Việc CC_A nằm dưới MAN không tự làm IT phân bổ 60% cho nó.

SAP mô tả sender được credit và receiver được debit theo rule trong [Analyzing Overhead Allocation Cycles](https://learning.sap.com/courses/explaining-cost-center-accounting/analyzing-overhead-allocation-cycles_a7f00fe8-713d-4818-aa24-bad313b1199d). Ca này chỉ dùng bản chất debit/credit để kiểm tổng, không quy định transaction hay allocation type chung cho mọi release.

### 8.3. Actual phân bổ và số cuối

IT 150 tạo phần nhận: A 90, B 45, Sales 15. Facilities 100 tạo phần nhận: A 40, B 30, Sales 20, Finance 10.

| Cost center | Actual nguồn | Debit nhận IT | Debit nhận FAC | Credit phân bổ đi | Actual sau phân bổ |
|---|---:|---:|---:|---:|---:|
| CC_A | 300 | 90 | 40 | 0 | 430 |
| CC_B | 200 | 45 | 30 | 0 | 275 |
| CC_SALES | 120 | 15 | 20 | 0 | 155 |
| CC_FIN | 80 | 0 | 10 | 0 | 90 |
| CC_IT | 150 | 0 | 0 | −150 | 0 |
| CC_FAC | 100 | 0 | 0 | −100 | 0 |
| Tổng | 950 | 150 | 100 | −250 | 950 |

Phép kiểm:

~~~
950 chi phí nguồn + 250 debit nội bộ − 250 credit nội bộ = 950
~~~

Nếu cộng nguồn 950 với debit nhận 250 mà bỏ credit sender, báo cáo thành 1.200 và đếm thêm cùng giá trị dịch vụ. Đây là lỗi phạm vi/dấu của phép tổng hợp, không phải phát sinh thêm 250 chi phí bên ngoài.

### 8.4. Plan sau phân bổ và chênh lệch

Plan IT 140 phân bổ: A 84, B 42, Sales 14. Plan Facilities 100 phân bổ: A 40, B 30, Sales 20, Finance 10.

| Cost center | Plan sau phân bổ | Actual sau phân bổ | Chênh Actual − Plan |
|---|---:|---:|---:|
| CC_A | 280 + 84 + 40 = 404 | 430 | +26 |
| CC_B | 210 + 42 + 30 = 282 | 275 | −7 |
| CC_SALES | 110 + 14 + 20 = 144 | 155 | +11 |
| CC_FIN | 90 + 10 = 100 | 90 | −10 |
| CC_IT | 0 | 0 | 0 net |
| CC_FAC | 0 | 0 | 0 net |
| Tổng | 930 | 950 | +20 |

Cầu nối của CC_A:

~~~
+20 chênh chi nguồn của A
 +6 nhận IT cao hơn plan: 90 − 84
  0 chênh Facilities
=+26 chênh sau phân bổ
~~~

Nếu chỉ gửi một con số +26 cho quản đốc A, họ chưa biết cần kiểm khoản nguồn hay dịch vụ nội bộ. Báo cáo cần tách thành phần và người giải thích.

CC_IT net variance 0 không làm biến mất chênh nguồn +10 giữa actual150 và plan140. Owner IT vẫn giải thích phần +10; phần này đã được chuyển vào A/B/Sales theo tỷ lệ 6/3/1 trong ca.

### 8.5. Roll-up sau phân bổ

| Nhánh chính | Plan sau phân bổ | Actual sau phân bổ | Chênh |
|---|---:|---:|---:|
| MAN | 404 + 282 = 686 | 430 + 275 = 705 | +19 |
| COM | 144 | 155 | +11 |
| CORP | 100 | 90 | −10 |
| SHARED | 0 net | 0 net | 0 net |
| C100 | 930 | 950 | +20 |

Hai góc nhìn đều hữu ích:

- Trước phân bổ: chủ dịch vụ thấy actual SHARED 250 và kiểm chi phí nguồn.
- Sau phân bổ: đơn vị nhận thấy tổng chi phí tiêu thụ, MAN 705.
- Toàn C100: tổng vẫn 950 khi bao gồm đủ sender/receiver và cùng phạm vi.

Không cộng MAN sau phân bổ 705 với toàn SHARED trước phân bổ 250 cùng các nhánh khác sau phân bổ; đó là trộn hai lớp và đếm lại dịch vụ.

### 8.6. Nhóm bổ sung và lỗi tổng hợp

Tạo góc nhìn “Digital” gồm CC_IT. Trước phân bổ, nhóm này có actual150. Standard hierarchy C100 vẫn950.

Nếu cộng “C100 950 + Digital150” để báo tổng công ty1.100, IT bị tính hai lần. Digital là lát cắt của cùng dữ liệu, không phải đơn vị nằm ngoài C100.

Sau phân bổ, net CC_IT là0. Nếu mục tiêu Digital cần theo dõi chi phí nguồnIT150, phải chọn đúng chỉ tiêu/lớp phát sinh. Không đổi hierarchy để giấu credit −150 rồi gọi kết quả mới là net standard report.

## 9. Dữ liệu chủ, thời gian hiệu lực và thay đổi tổ chức

### 9.1. Không phải mọi trường đều có cùng tính thời gian

Một số trường có thể thay theo ngày, một số theo kỳ/năm hoặc không time-dependent theo mô hình ứng dụng. Không giả định sửa bất kỳ trường nào cũng tạo được một lát lịch sử có hiệu lực từ ngày chọn.

SAP liệt kê các loại time dependency và hạn chế trong [Cost Center Master Data, on-premise 2025 FPS02](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ab0ad553088f4308e10000000a174cb4.html?locale=en-US). Chẳng hạn hierarchy area trong mô hình mô tả là time-independent, còn các trường tổ chức khác có quy tắc riêng.

Trong Global Hierarchies, validity timeframes là lớp quản lý cấu trúc có hiệu lực. Không đánh đồng timeframe của hierarchy với time dependency của trường hierarchy area trong mọi cost center master.

### 9.2. Chuyển owner không tự chuyển chứng từ lịch sử

Giả sử trưởng Sales thay đổi từ 01/07. Cần xác nhận ai chịu trách nhiệm giải thích tháng 6, ai xử lý tháng 7, user/workflow/substitute thay đổi thế nào và dữ liệu nào có hiệu lực từ ngày đó.

Đổi tên owner không tự chuyển chi phí tháng 6 sang một cost center khác. Chuyển cost center sang nhánh khác cũng không tự tạo bút toán reclass trên FI/CO.

Khi report sử dụng hierarchy hiện tại để tổng hợp dữ liệu quá khứ, cách trình bày lịch sử có thể khác cách “as-was” tại thời điểm cũ. Phải nêu rõ báo cáo dùng cơ cấu nào, không coi đổi nhóm là thay đổi bản chất chứng từ.

### 9.3. Tái tổ chức cần kiểm bốn lớp

| Lớp | Câu hỏi |
|---|---|
| Master | Validity, owner, company code/profit center/category thay thế được không, có hạn chế gì? |
| Hierarchy | Cây nào, timeframe nào, đã active/runtime đúng chưa? |
| Dependencies | PO, asset, work center, HR, plan/budget, cycle, workflow và tích hợp dùng mã nào? |
| Reporting | Dùng cơ cấu lịch sử hay cơ cấu mới để so plan/actual, có mapping giải thích không? |

Không đổi company code hoặc profit center của một mã đã có actual như một thao tác báo cáo đơn giản. Có hạn chế theo dữ liệu và chức năng của release; cần đánh giá trước khi chọn tiếp tục mã hay tạo mã mới/chuyển đổi có kiểm soát.

### 9.4. Đóng mã cũ có kiểm soát

Khi một cost center không còn dùng, xác định ngày ngừng nhận nghiệp vụ mới, các locks phù hợp, plan/budget còn lại, hợp đồng/PO mở và các allocation đang tham chiếu.

Không xóa lịch sử chỉ để mã không còn trên value help. SAP nêu việc thay validity có transactional references bị hạn chế trong [Editing Cost Centers, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/dc6205f7d00f4aba9040e65a2a8935ab.html?locale=en-US&q=costing+sheet).

Cần kiểm cả nghiệp vụ lùi ngày sau khi thay đổi. Một master hết hiệu lực hoặc bị khóa có thể làm nghiệp vụ phát sinh theo ngày khác gặp lỗi; quyết định xử lý phải gắn với kỳ và căn cứ thực tế.

## 10. Hierarchy không tự tạo kiểm soát ngân sách hoặc quyền phê duyệt

### 10.1. Plan, budget và approval là các lớp riêng

Có plan ở cost center giúp so actual với kỳ vọng. Điều đó không tự chặn một chứng từ khi vượt plan. Nếu doanh nghiệp cần budget availability control, phải có chức năng, profile, category và các điều kiện được cấu hình phù hợp.

SAP mô tả budget availability control cần cấu hình relevant cost items, tolerance và system response, rồi gán profile cho đối tượng tại [Budget Availability Control, on-premise 2025 FPS02](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/30cb8deab95e4d8c9420aeabb2ae496f.html?q=OBYA).

Do đó, không kết luận “nhánh MAN có kế hoạch 686 nên hệ thống sẽ không cho ghi hơn 686”. Nhánh hierarchy không tự trở thành budget object và plan chưa tự là ngân sách kiểm soát.

Trong mô hình có budget-carrying cost center, việc gán đối tượng chịu ngân sách là một thiết kế cụ thể; không được suy từ cost center nằm dưới một nút cha mà cho rằng mọi child tự dùng ngân sách của nút đó.

### 10.2. Quyền xem và sửa không tự kế thừa theo sơ đồ quản lý

Trưởng bộ phận có thể cần xem các cost centers thuộc phạm vi, nhưng quyền cụ thể phụ thuộc app, role và restriction types. Không giả định người ở nút cha tự có mọi quyền trên nút con.

Public Edition 2608, Manage Cost Centers phiên bản mới có quy tắc authorization khác phiên bản cũ, gồm các restrictions liên quan Cost Center và Company Code. Xem [Manage Cost Centers (New Version)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/fa8f7e6786974fa0bb1cfd0266a98f36.html?q=local+chart+of+account).

Vì vậy, khi chuyển app hoặc migration hierarchy, cần kiểm quyền thực tế bằng vai trò sử dụng. Không khẳng định một hierarchy migration đã bảo toàn mọi quyền chỉ vì cấu trúc cây nhìn giống trước.

### 10.3. Phê duyệt khoản chi cần kịch bản riêng

Một yêu cầu mua có thể gán nhiều cost centers, supplier invoice có nhiều account assignments hoặc liên quan asset/WBS. Rule người duyệt phải xác định đúng đối tượng và trường được kịch bản hỗ trợ.

Không lấy owner của một nút report rồi coi đó là người duyệt cho mọi chứng từ của các cost centers dưới nó. Cần điều kiện workflow, rule nhận, thẩm quyền, người thay thế và xử lý trường hợp thiếu user.

Phân tách rõ người đề nghị chi, người phê duyệt, người bảo trì master và người chạy phân bổ theo thiết kế doanh nghiệp. Không điền cùng một user cho mọi cost center chỉ để workflow không báo lỗi.

## 11. Quy trình thiết kế và triển khai có thể kiểm chứng

### Bước 1 — Thu thập các quyết định quản lý cần hỗ trợ

Bắt đầu từ câu hỏi của người quản lý: cần xem chi nguồn của IT hay tổng chi phí của phân xưởng sau phân bổ; cần lập kế hoạch ở cấp nào; ai giải thích chênh lệch; có cần góc nhìn địa điểm hoặc chức năng không?

Ghi các quyết định này thành yêu cầu. Một sơ đồ HR hoặc danh sách G/L chưa đủ để quyết định toàn bộ hierarchy.

Đồng thời xác định controlling area, company codes, chart/currency và mô hình hierarchy hiện tại. Không tự mở rộng phạm vi sang cấu hình nền khác nếu chỉ cần thiết kế cost centers trong phạm vi đã được xác nhận.

### Bước 2 — Xây danh mục vùng trách nhiệm và các trường master

Cho mỗi đơn vị đề xuất, điền purpose, owner, nguồn chi phí, ngày hiệu lực, company code và thuộc tính cần thiết. So với các tiêu chí tách/gộp để tránh tạo mã trùng mục đích.

Dùng khóa controlling area + cost center khi truy nguyên. Không coi cost center ID đứng riêng luôn đủ phân biệt giữa các controlling areas hoặc hệ thống.

Xác định quy tắc đặt mã có thể duy trì. Mã có thể gợi ý chức năng hoặc pháp nhân, nhưng dữ liệu tổ chức phải được quản lý bằng trường và hierarchy, không chỉ giải mã ký tự trong tên.

### Bước 3 — Dựng standard hierarchy và kiểm bao phủ

Lập root và các nhánh theo trách nhiệm chính. Mọi cost center trong phạm vi cần có vị trí rõ; các nhánh ở cùng mức cộng tổng không nên giao nhau.

Kiểm danh sách master đối chiếu với danh sách thành viên hierarchy theo ngày/phạm vi. Đừng chỉ mở từng nhánh bằng mắt rồi kết luận đã đủ.

Ba câu hỏi kiểm đơn giản:

~~~
Có cost center nào trong phạm vi chưa được đưa vào cây?
Có cost center nào xuất hiện lặp trong các nhánh sẽ cộng chung?
Có node nào đang bị dùng nhầm như một cost center nhận chi phí?
~~~

Với công cụ có consistency/duplicate checks, dùng đúng chức năng. Không bỏ kiểm tra ambiguity để ép lưu một standard hierarchy có cost center trùng.

### Bước 4 — Thiết kế các góc nhìn bổ sung và consumer

Chỉ tạo nhóm/hierarchy bổ sung khi có câu hỏi phân tích hoặc nghiệp vụ rõ. Ghi nó phục vụ report nào, allocation nào và có cần dùng như group trong app tương thích không.

Global hierarchies cần trạng thái/hiệu lực phù hợp. SAP mô tả create, edit, activate/deactivate và các hierarchy types theo business role tại [Manage Global Hierarchies, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/10af385989f04c2d9926ca1bd7ccedd5.html?locale=en-US).

Không giả định Save bằng Active hoặc một hierarchy xuất hiện trong app bảo trì nghĩa là report đã dùng được ngay. Với set-based groups, kiểm report relevance/runtime khi consumer yêu cầu.

### Bước 5 — Gắn trách nhiệm và quy trình xử lý

Điền owner và user liên quan, thống nhất người thay, người giải thích phân bổ và người quản lý dữ liệu chủ.

Kiểm workflow cần dùng có đọc đúng trường không; kiểm quyền riêng. Đối với người chỉ xem báo cáo, không cấp quyền sửa master hoặc chạy cycle chỉ vì họ là owner chi phí.

Ghi thời hạn xác nhận chênh lệch, cách gửi/ghi nhận giải thích và cơ chế escalation nội bộ được doanh nghiệp chọn. Đây là phần vận hành, không tự sinh từ cây SAP.

### Bước 6 — Kiểm nguồn account assignment

Dùng một tập nghiệp vụ đại diện: hóa đơn điện, chi phí IT, khấu hao tài sản, dịch vụ mua ngoài hoặc hoạt động nội bộ thuộc phạm vi thực tế.

Xem cost center cuối cùng trên chứng từ; kiểm company code, validity, profit center/functional area nếu có và logic default/derivation. Người nhập chọn đúng trong màn hình ban đầu chưa bảo đảm mọi bước follow-up đều giữ đúng assignment.

Nếu một tài sản hoặc work center đang tham chiếu cost center cũ, đổi hierarchy không tự sửa đối tượng ấy. Cần xử lý dependency ở đúng nguồn.

### Bước 7 — Kiểm plan, allocation và tổng báo cáo

Dùng số liệu có thể tính tay như ca mục 8. Kiểm riêng trước phân bổ và sau phân bổ, sender credit, receiver debit và tổng cùng phạm vi.

So plan và actual ở cùng lớp: trước với trước hoặc sau với sau. Không so actual sau phân bổ 430 của A với plan trực tiếp 280 rồi báo chênh 150; chênh đúng sau phân bổ của A trong ca là 26.

Nếu cycle sử dụng group/hierarchy, kiểm cost center mới có tự lọt vào tập sender/receiver không. Một thay đổi cây có thể làm phạm vi cycle dùng nhóm động thay đổi dù không sửa tỷ lệ trong segment.

### Bước 8 — Kiểm thay đổi hiệu lực và lịch sử

Chuẩn bị một ngày trước và một ngày sau mốc thay đổi. Kiểm master, hierarchy và report theo cách consumer sử dụng key date/timeframe.

Xác định plan/actual lịch sử sẽ giữ cơ cấu cũ hay được trình bày lại theo cơ cấu mới. Có mapping và giải thích khi so hai kỳ khác cấu trúc.

Không tự sao chép toàn bộ actual sang mã mới để báo cáo có cùng nhánh. Chỉ hạch toán chuyển/reposting khi có nghiệp vụ và căn cứ phù hợp, giữ reference và kiểm ảnh hưởng tổng.

### Bước 9 — Ghi nhận kết quả kiểm chứng chức năng

Một bộ kiểm nên có các tình huống giúp phân biệt thiết kế đúng với thiết kế chỉ nhìn hợp lý:

| Tình huống kiểm | Kết quả cần xác nhận |
|---|---|
| Ghi một chi phí đúng cost center | Dòng nguồn và report cùng đúng account assignment |
| Ghi vào ngày không hợp lệ hoặc khóa áp dụng | Hệ thống phản ứng theo kiểm soát được cấu hình |
| Chọn nhánh standard hierarchy | Danh sách và tổng bao phủ đúng cost centers |
| Xem một nhóm bổ sung giao với standard | Nhận biết cùng dữ liệu, không cộng ngang thành tổng mới |
| Chạy phân bổ mẫu | Tổng sender credit = receiver debit trong phạm vi ca |
| Xem vai trò chỉ đọc | Quyền đúng app/phạm vi, không tự có quyền sửa |
| Workflow có user/thiếu user | Rule người nhận và fallback được kiểm đúng kịch bản |
| Tái tổ chức | Báo cáo trước/sau dùng đúng cơ cấu và ngày có hiệu lực |

Đây là kiểm chứng của giải pháp được thiết kế, không chỉ kiểm nút Save thành công. Với môi trường thực hành không có đủ app/quyền, ghi phần chưa kiểm được thay vì kết luận đã hoạt động.

### Bước 10 — Bàn giao danh mục và quy tắc vận hành

Tài liệu bàn giao cần có cây chính, các góc nhìn bổ sung, danh mục master, ma trận trách nhiệm, quy tắc thay đổi và consumers bị ảnh hưởng.

Không chỉ bàn giao ảnh chụp hierarchy. Người vận hành cần biết khi có phòng ban mới, đổi owner, mã ngừng dùng hoặc khoản phân bổ bị phản đối thì ai tiếp nhận và kiểm các bước nào.

## 12. Những lỗi thiết kế thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm | Cách xử lý theo nguyên tắc |
|---|---|---|
| Chi phí không có người giải thích | Owner rỗng, không còn hiệu lực hoặc trách nhiệm mơ hồ | Cập nhật trách nhiệm và quy trình kỳ |
| Tổng node cao hơn tập master | Lặp thành viên, phạm vi sai hoặc trộn subtotal | Kiểm danh sách thành viên và cách report tổng hợp |
| Tổng node thấp hơn kỳ vọng | Thiếu cost center, validity, filter hoặc runtime chưa cập nhật | So master với hierarchy và consumer |
| Finance node không nhận được posting | Node không phải đối tượng hạch toán | Tạo/chọn cost center thực phù hợp |
| Cost center đúng cây nhưng sai pháp nhân | Chỉ dựa tên node, master company code sai | Kiểm master và source assignment |
| Một mã dùng chung cho quá nhiều mục đích | Thiết kế chi tiết chưa đáp ứng trách nhiệm | Đánh giá tách theo owner và nguồn dữ liệu |
| Quá nhiều mã trống | Tạo theo HR/dự án ngắn hạn mà không có nhu cầu chi phí | Rà soát tách/gộp và đối tượng thay thế |
| IT net0 nên bị bỏ khỏi đánh giá | Chỉ nhìn sau phân bổ | Xem cost source, driver và chất lượng dịch vụ |
| Tổng sau phân bổ tăng | Bỏ credit sender hoặc cộng hai lớp | Giữ debit/credit cùng phạm vi |
| Đổi hierarchy nhưng allocation chưa đổi | Cycle dùng tập khác hoặc dữ liệu tĩnh | Kiểm group/segment thực tế |
| Đổi hierarchy làm allocation đổi ngoài ý muốn | Cycle dùng nhóm có membership thay đổi | Phân tích where-used trước thay đổi |
| Người chịu trách nhiệm không nhận workflow | Rule/field/user/authorization chưa phù hợp | Kiểm kịch bản và log người nhận |
| Người quản lý thấy quá nhiều cost centers | Quyền/restrictions không theo kỳ vọng | Kiểm app version và role, không chỉ owner |
| Đã save cây nhưng report không thấy | Draft, hiệu lực, activation hoặc runtime | Kiểm trạng thái và consumer |
| Tháng trước đổi tổng khi tái tổ chức | Report dùng cơ cấu hiện tại hoặc hierarchy khác | Xác định as-was/as-is và version |
| Vượt plan vẫn posting được | Plan không tự là BAC | Kiểm thiết kế budget control riêng |
| Cost center thu gom tồn lâu | Rule, driver, owner hoặc cycle thiếu | Khoanh số dư và xử lý quy trình |
| Cùng tổng nhưng plan/actual variance sai | Khác category, lớp phân bổ, currency hoặc kỳ | Đồng bộ cơ sở so sánh |

Không tự sửa số tiền để làm cho hierarchy “đẹp”. Cây tổ chức là cấu trúc tổng hợp; sai hạch toán phải truy đến chứng từ, sai allocation phải truy cycle/driver, sai quyền phải xử lý role/restrictions.

## 13. Bài thực hành độc lập

### 13.1. Bối cảnh và yêu cầu thiết kế

Controlling area K200 có company code C200 trong phạm vi bài. Đơn vị triệu VND, cùng currency, cùng kỳ kế toán. Không có tỷ giá, liên công ty, statistical postings hoặc nghiệp vụ khác.

Doanh nghiệp có:

- Phân xưởng P với quản đốc P chịu trách nhiệm overhead.
- Bộ phận Sales với trưởng Sales.
- Bộ phận Admin với trưởng Admin.
- IT dùng chung có trưởng IT quản lý chi nguồn và dịch vụ.
- Utilities thu gom điện chung có người quản lý cơ sở vật chất.

Doanh nghiệp muốn một hierarchy trách nhiệm chính và một góc nhìn bổ sung “Digital” chứa IT. Một đề xuất khác muốn đặt IT ở cả nhánh Services và Admin trong cây trách nhiệm chính, rồi cộng cả hai nhánh.

Chi phí tháng trước phân bổ:

| Cost center | Plan nguồn | Actual nguồn |
|---|---:|---:|
| P | 240 | 250 |
| SALES | 95 | 100 |
| ADMIN | 75 | 80 |
| IT | 110 | 120 |
| UTIL | 50 | 50 |
| Tổng | Tự tính | Tự tính |

Rule được phê duyệt, áp giống nhau cho plan và actual:

| Sender | P | SALES | ADMIN | Tổng |
|---|---:|---:|---:|---:|
| IT | 50% | 25% | 25% | 100% |
| UTIL | 60% | 20% | 20% | 100% |

Chỉ có năm cost centers trong tập. Toàn bộ phân bổ nằm giữa chúng; không settlement ra sản phẩm hoặc đối tượng khác.

Các tình huống quản trị:

- Trưởng IT đổi từ 01/07. Tháng 6 đã có chi phí và cần giải thích.
- Trưởng Sales muốn tự động chặn mọi posting vượt plan tháng chỉ bằng cách được gán Person Responsible.
- Người dùng muốn tạo một cost center riêng cho chiến dịch quảng cáo kéo dài hai tuần, nhưng chưa có người quản lý chi phí độc lập hay nhu cầu kế hoạch riêng.
- Trong hệ thống mục tiêu, cần xác định loại hierarchy và app đang dùng trước khi triển khai; đề không cho phép mặc định đây là set-based hay global.

### 13.2. Yêu cầu tự làm

1. Dựng cây trách nhiệm chính bao phủ đủ năm cost centers, phân biệt node và đối tượng nhận hạch toán.
2. Đánh giá đề xuất IT xuất hiện ở hai nhánh chính; thiết kế góc nhìn Digital phù hợp.
3. Tính tổng plan/actual trước phân bổ và variance.
4. Tính plan/actual sau phân bổ của từng cost center và các nhánh; kiểm tổng không tăng.
5. Giải thích trách nhiệm của trưởng IT và các đơn vị nhận khi IT net về0.
6. Đánh giá đề xuất kiểm soát vượt plan của trưởng Sales và cost center chiến dịch hai tuần.
7. Nêu các bước cần kiểm khi đổi trưởng IT từ 01/07, đặc biệt với tháng6, workflow và quyền.
8. Nếu báo cáo cộng actual nguồn với toàn bộ debit nhận phân bổ mà bỏ credit sender, nó ra bao nhiêu? Giải thích lỗi.
9. Viết kết luận bàn giao ngắn, nêu những gì còn cần xác nhận tại hệ thống.

Tự làm trước khi xem đáp án. Không dùng việc net IT bằng0 để suy chi nguồn của IT không cần quản lý.

## 14. Đáp án và giải thích

### 14.1. Cây trách nhiệm chính

Một thiết kế hợp lệ trong phạm vi ca:

~~~
STD_K200
  C200
    OPERATIONS
      P
    COMMERCIAL
      SALES
    CORPORATE
      ADMIN
    SHARED_SERVICES
      IT
      UTIL
~~~

STD_K200, C200 và các nhánh là node. P, SALES, ADMIN, IT và UTIL là các cost centers thực tế. Không ghi hóa đơn điện vào node SHARED_SERVICES nếu node đó không phải một đối tượng nhận hạch toán.

Có thể chọn tên/cấp cây khác nếu giải thích được trách nhiệm và vẫn bao phủ đủ, không trùng tại cùng phạm vi. Không có yêu cầu của SAP bắt buộc phải đúng bốn nhánh tiếng Anh này.

### 14.2. IT trong nhiều góc nhìn

IT chỉ có một vị trí trong cây trách nhiệm chính theo thiết kế ca. Góc nhìn Digital có thể tham chiếu cùng IT mà không tạo thêm cost center.

Trước phân bổ, tổng công ty actual600 và Digital actual120. Không cộng thành720 vì Digital là tập con của cùng dữ liệu.

Nếu công cụ/consumer cho phép nhóm giao nhau, vẫn phải hiểu quy tắc tổng của nó. Với báo cáo tổng công ty trong bài, dùng tập cost centers duy nhất hoặc cây chính không giao nhau.

### 14.3. Tổng trước phân bổ

~~~
Plan = 240 + 95 + 75 + 110 + 50 = 570
Actual = 250 + 100 + 80 + 120 + 50 = 600
Variance Actual − Plan = +30
~~~

Đây là tổng của đúng năm cost centers và các loại chi phí trong dữ kiện. Chưa có căn cứ gọi600 là toàn bộ chi phí P&L của một company code thật.

### 14.4. Phân bổ actual

IT120 phân bổ: P60, Sales30, Admin30. UTIL50 phân bổ: P30, Sales10, Admin10.

| Cost center | Nguồn actual | Nhận IT | Nhận UTIL | Credit đi | Net sau |
|---|---:|---:|---:|---:|---:|
| P | 250 | 60 | 30 | 0 | 340 |
| SALES | 100 | 30 | 10 | 0 | 140 |
| ADMIN | 80 | 30 | 10 | 0 | 120 |
| IT | 120 | 0 | 0 | −120 | 0 |
| UTIL | 50 | 0 | 0 | −50 | 0 |
| Tổng | 600 | 120 | 50 | −170 | 600 |

~~~
600 + 170 debit nhận − 170 credit sender = 600
~~~

Nếu cộng nguồn600 với debit170 mà bỏ credit, báo cáo ra770, thừa170. Phân bổ nội bộ trong phạm vi ca không làm phát sinh thêm170 chi bên ngoài.

### 14.5. Phân bổ plan và variance

IT plan110 phân bổ: P55, Sales27,5, Admin27,5. UTIL plan50 phân bổ: P30, Sales10, Admin10.

| Cost center | Plan sau | Actual sau | Chênh |
|---|---:|---:|---:|
| P | 240 + 55 + 30 = 325 | 340 | +15 |
| SALES | 95 + 27,5 + 10 = 132,5 | 140 | +7,5 |
| ADMIN | 75 + 27,5 + 10 = 112,5 | 120 | +7,5 |
| IT | 0 net | 0 net | 0 net |
| UTIL | 0 net | 0 net | 0 net |
| Tổng | 570 | 600 | +30 |

Cầu nối variance P là +10 nguồn của P và +5 nhận IT cao hơn plan. Sales là +5 nguồn và +2,5 IT. Admin là +5 nguồn và +2,5 IT.

Tổng chênh nguồn IT+10 được chuyển vào ba receiver theo5/2,5/2,5. Không cần cộng +10 này thêm một lần vào total variance +30 sau phân bổ.

### 14.6. Trách nhiệm sau khi net IT bằng0

Trưởng IT vẫn giải thích actual120 so plan110, hợp đồng, sử dụng nguồn lực và chất lượng dịch vụ. Người nhận kiểm căn cứ 50/25/25 hoặc dữ liệu driver nếu quy trình dùng driver, đồng thời chịu trách nhiệm phần nhu cầu sử dụng trong khả năng quản lý.

Controller kiểm sender credit, receiver debit, cost scope và tổng. Không gán toàn bộ chênh IT cho receiver mà không cho họ thấy nguồn và rule.

UTIL đúng plan50 nhưng vẫn cần người xác nhận chi phí nguồn và tiêu thức. “Không lệch plan” không tự chứng minh assignment và allocation đúng.

### 14.7. Plan, budget và chiến dịch ngắn hạn

Gán Person Responsible không tự kích hoạt chặn vượt plan. Nếu cần availability control, phải xác định budget object/category/profile, tài khoản liên quan, tolerance, system response và nghiệp vụ được kiểm trong edition đang triển khai.

Nếu cần workflow duyệt chi, đó là thiết kế riêng với recipient rule/user/quyền. Hierarchy và owner là dữ liệu đầu vào có thể được dùng, không phải toàn bộ giải pháp.

Chiến dịch hai tuần chưa có trách nhiệm chi phí độc lập trong đề. Cần xem xét đối tượng project/order hoặc chiều tracking được hỗ trợ trước khi tạo cost center. Nếu sau phân tích có lý do quản lý ổn định/đặc thù đủ rõ, mới đặc tả mã; không quyết định chỉ vì muốn có một dòng báo cáo chiến dịch.

### 14.8. Đổi trưởng IT từ 01/07

Cần ghi nhận người chịu trách nhiệm giai đoạn trước/sau, bảo trì trường theo time dependency được ứng dụng hỗ trợ và kiểm mốc hiệu lực.

Giữ khả năng giải thích tháng6 theo owner/quy trình chốt đã thống nhất. Không tự đổi chi phí tháng6 sang một cost center mới chỉ vì thay người quản lý.

Kiểm User Responsible nếu workflow dùng, business user và người thay, quyền xem/sửa, role restrictions và các báo cáo. Quyền của người cũ không tự được thu hồi chỉ vì trường owner đã đổi.

Nếu thay cả hierarchy, kiểm mô hình set/global, thời gian hiệu lực, trạng thái/runtime và consumer. Không giả định trường hierarchy area time-independent và hierarchy timeframe luôn có cùng hành vi trong mọi phiên bản.

### 14.9. Kết luận mẫu

“Thiết kế gồm năm cost centers nhận hạch toán, mỗi mã có một vị trí trong cây trách nhiệm chính và owner rõ. Digital là góc nhìn tham chiếu IT, không cộng thêm vào tổng công ty. Actual nguồn600 và plan570 nối được với net sau phân bổ tương ứng, variance+30. IT/UTIL net0 vẫn được quản lý theo chi nguồn và driver. Trước triển khai cần xác nhận mô hình hierarchy, consumer, quyền, workflow và chức năng budget control của hệ thống.”

Đây là kết luận thiết kế trong phạm vi đề. Việc tạo/sửa dữ liệu thật còn cần danh mục master hoàn chỉnh, các tham chiếu đang sử dụng và kiểm chứng chức năng theo quy trình doanh nghiệp.

## 15. Danh mục bàn giao thiết kế

| Thành phần | Nội dung tối thiểu |
|---|---|
| Phạm vi tổ chức | Controlling area, company codes, currency và thời kỳ áp dụng |
| Cây chính | Root, nodes, cost centers, tiêu chí chia nhánh và kiểm bao phủ |
| Góc nhìn bổ sung | Mục đích, thành viên giao nhau, consumers và cách tổng hợp |
| Dữ liệu chủ | IDs, tên, category, tổ chức, hiệu lực, owner và các tham số cần thiết |
| Trách nhiệm | Chủ chi phí nguồn, đơn vị nhận, controller, master steward, người duyệt và quyền |
| Phân bổ | Sender/receiver, cost scope, driver, plan/actual và tổng kiểm soát |
| Thay đổi tổ chức | Ngày chuyển, dependencies, mapping lịch sử và báo cáo as-was/as-is |
| Kiểm chứng | Ca nguồn, hierarchy totals, allocation, quyền/workflow và phần chưa kiểm |
| Vận hành | Quy trình tạo/đổi/đóng mã, xử lý ngoại lệ và nhịp xác nhận chi phí |

Một thiết kế đạt yêu cầu phải nối được từ chứng từ đến cost center, từ cost center đến người giải thích và từ chi phí chi tiết đến tổng hierarchy trong cùng phạm vi. Khi phân bổ hoặc tái tổ chức, các mối nối ấy vẫn phải giải thích được, thay vì chỉ giữ được hình dạng cây.
