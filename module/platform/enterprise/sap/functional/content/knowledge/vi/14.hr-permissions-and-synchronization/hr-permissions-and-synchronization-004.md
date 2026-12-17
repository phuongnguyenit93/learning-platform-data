# Lập bảng ánh xạ nhân viên, đơn vị tổ chức, company code và cost center giữa HR với SAP S/4HANA

## 1. Một bảng ánh xạ tốt phải giải thích được cả danh tính và chi phí

HR ghi nhận một nhân viên chuyển từ đơn vị A sang B, còn SAP S/4HANA cần các khóa hợp lệ để lưu phân công, nhận dữ liệu thời gian hoặc hạch toán chi phí. Hai bên có thể dùng mã và mô hình khác nhau. Nếu chỉ ghép theo tên nhân viên hoặc tên phòng ban, dữ liệu có thể đến đúng một màn hình nhưng bị ghi sai người, sai công ty hoặc sai cost center.

Bảng ánh xạ phải trả lời được: **mã nguồn nào đại diện đối tượng nào, đổi sang khóa đích nào, trong phạm vi hệ thống và thời gian nào, theo quy tắc nào, do ai chịu trách nhiệm**. Kết quả cuối cần được đối chiếu tới các khoảng phân công và chứng từ nghiệp vụ, không dừng ở một thông báo truyền thành công.

Bài thuộc chương **Quyền và đồng bộ HR** của **SAP_FUNCTIONAL**. Trọng tâm là lập và kiểm bảng ánh xạ giữa HR, chẳng hạn Employee Central, với SAP S/4HANA theo kiến trúc triển khai thực tế. Các nội dung về mua hàng, tài chính và kiểm soát chi phí liên quan khi employee hoặc cost assignment được dùng trong giao dịch và sổ cái.

Sau bài học, người học cần có khả năng:

- Phân biệt người, employment, user account và các định danh nhân sự tại hệ thống đích.
- Tách đơn vị tổ chức HR khỏi company code và cost center.
- Xác định nguồn chuẩn và chiều đồng bộ của từng loại dữ liệu.
- Lập các bảng định danh, mapping giá trị và phân công theo hiệu lực có khóa rõ.
- Kiểm mapping company code/cost center cùng controlling area, trạng thái và thời gian sử dụng.
- Phân biệt lỗi mapping, thiếu master, lỗi ghi dữ liệu đích và lỗi phân quyền.
- Gửi bù hoặc xử lý lại một thay đổi mà không tạo thêm nhân viên hay nhân đôi chi phí.
- Truy một khoản hồi tố theo ngày làm việc gốc, giữ riêng kỳ ghi sổ.

Bài sử dụng **HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm**, thuộc ngữ cảnh **nhan-su-tien-luong** được giao. Các dữ kiện cần dùng được nêu đầy đủ ở từng phần; không chép toàn bộ bộ đề và không cộng các nhánh thử độc lập.

Các mã NV-07, U-07, NS01, A/B, CC-A/CC-B và các chứng từ trong HR-07 là dữ liệu giả lập. Không dùng hồ sơ hoặc thông tin ngân hàng thật. Bài không có dữ liệu tenant, client, personnel number, workforce identifier, BP hoặc controlling area kỹ thuật đã triển khai. Những ô kỹ thuật chưa được cung cấp sẽ được ghi rõ là cần xác nhận; không tự biến nhãn nghiệp vụ thành một mã thật đã tồn tại trong SAP.

## 2. Xác định kiến trúc trước khi chọn tên trường hoặc bảng kỹ thuật

### 2.1. “HR với S/4HANA” chưa chỉ ra một giao diện duy nhất

| Kiến trúc có thể gặp | Đặc điểm cần xác nhận | Không nên suy |
|---|---|---|
| Employee Central tích hợp SAP HCM for S/4HANA | Person/employment liên hệ các định danh như personnel number và các records nhân sự được hỗ trợ | Mọi tenant đều có cùng BIB mapping hoặc cùng infotypes được dùng |
| Employee Central tích hợp S/4HANA Cloud workforce | Workforce person, work agreement, BP và identifiers theo kịch bản | Chỉ nhìn BP đã đủ xác minh work agreement và cost assignment |
| HR khác gửi dữ liệu qua middleware/API | Cần hợp đồng dữ liệu, key mapping, trạng thái và nguồn chuẩn riêng | Tên field giống EC có nghĩa cơ chế EC chuẩn đang được dùng |
| S/4HANA Financials cung cấp cost centers cho HR | Dữ liệu tài chính có thể đi từ S/4HANA sang HR trước khi HR gửi employee assignments | Tất cả master đều do HR tạo và gửi một chiều sang S/4HANA |
| Báo cáo hoặc hệ thống phụ nhận bản sao | Có thêm mapping và cutoff/refresh của hệ thống nhận | Report đúng nghĩa dữ liệu nghiệp vụ đích đã được ghi đúng |

Trước khi cấu hình, ghi sản phẩm, release, tenant/client, integration package/interface và chiều dữ liệu được phê duyệt. Không lấy hướng dẫn dành cho implementation cũ hoặc một phương thức Cloud áp vào mọi mô hình.

### 2.2. Một hệ thống có thể làm nguồn chuẩn cho loại này nhưng là nơi nhận của loại khác

Employee/job information có thể do HR làm nguồn. Cost center tài chính có thể do S/4HANA làm nguồn và được sao sang HR để chọn trong phân công. Các mapping keys hoặc quy tắc chuyển đổi lại có owner tích hợp riêng.

SAP mô tả kịch bản qua SAP Master Data Integration trong đó S/4HANA Financials là nguồn tạo/cập nhật cost centers, còn Employee Central sử dụng chúng cho workforce data. Đây là một kịch bản cụ thể, không phải tuyên bố mọi landscape đều dùng MDI. [SAP – Cost Center Integration from SAP Master Data Integration to Employee Central](https://help.sap.com/docs/successfactors-employee-central/integrating-sap-successfactors-employee-central-with-sap-master-data-integration/scenario-integrating-cost-center-from-sap-master-data-integration-to-employee-central).

Bảng nguồn chuẩn mẫu:

| Loại dữ liệu | Owner nghiệp vụ cần xác định | Nơi thay đổi chuẩn | Chiều gửi cần ghi |
|---|---|---|---|
| Danh tính/person và employment | HR | Theo kiến trúc HR đã duyệt | HR → các nơi nhận thích hợp |
| Đơn vị tổ chức | HR hoặc chủ cơ cấu | Theo mô hình tổ chức | Theo từng interface |
| Company code | Kế toán/cấu hình doanh nghiệp | Hệ thống tài chính/cấu hình chuẩn | Sang mapping/HR theo thiết kế |
| Cost center | CO/kế toán quản trị | Nguồn master tài chính đã duyệt | Sang HR và các nơi nhận cần dùng |
| Cross-system keys | Nhóm tích hợp với HR/kế toán xác nhận | Công cụ mapping chuẩn được giao | Theo từng loại key |
| Transaction references | Ứng dụng tạo nghiệp vụ | Nguồn chứng từ | Theo luồng giao dịch |

Không sửa bản sao HR của cost center để đi vòng quy trình tài chính nếu master được sở hữu ở S/4HANA. Cũng không thay company code trong mapping chỉ để một employee record được nhận mà chưa có quyết định tổ chức.

### 2.3. Bảng thiết kế không thay cấu hình runtime

Một spreadsheet hoặc bảng Markdown có thể là tài liệu yêu cầu được duyệt. Nó không chứng minh middleware value mapping, target customizing hoặc lookup đã được triển khai cùng nội dung.

Mỗi dòng cần liên hệ được đến cấu hình/runtime và bằng chứng thử. Nếu runtime vẫn dùng mapping version cũ, việc bảng thiết kế đã ký đúng không đủ nghiệm thu.

## 3. Bốn loại định danh cần tách

### 3.1. Người và employment

Person đại diện người. Employment/assignment đại diện mối quan hệ làm việc trong mô hình nhân sự; một người có thể có nhiều employments trong một số kịch bản. Quy tắc đếm, tạo mới và liên kết phụ thuộc kiến trúc.

HR-07 chỉ cung cấp **một NV-07 và hai bản ghi phân công A/B**. Không tự diễn giải hai dòng phân công thành hai persons hoặc hai employments. Điều chuyển trong cùng NS01 của ca không phải một tình huống tạo người mới.

Trong một số mô hình SAP HCM for S/4HANA, personnel number gắn với person/personnel assignment theo cách triển khai, còn central person hỗ trợ liên hệ tự nhiên của người. Không giả định mọi employee chỉ có đúng một personnel number cho mọi lịch sử. [SAP – Employee in SAP HCM for S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c6c3ffd90792427a9fee1a19df5b0925/e30e41f92ae5423f9c59e66933c33851.html).

### 3.2. Mã đăng nhập không phải mặc định mã employee

U-07 là mã đăng nhập được giao cho NV-07. Nó không tự là person-id-external, employment ID, personnel number hoặc BP ID. Trong một tenant, các giá trị có thể giống do quy ước; sự giống nhau cần được xác nhận bằng mapping, không dùng làm giả định.

Đổi username không được tự tạo nhân viên mới nếu danh tính nghiệp vụ không đổi. Ngược lại, account có thể được vô hiệu hóa sau nghỉ việc mà lịch sử nhân viên vẫn phải được giữ.

Email, họ tên hoặc tên hiển thị có thể thay đổi và có thể trùng. Không dùng các giá trị này làm khóa duy nhất để nối lương, cost assignment hoặc bank payment.

### 3.3. Personnel/workforce identifiers và BP

S/4HANA có các mô hình employee/workforce/BP khác nhau theo triển khai. Trong mô hình employee BP mới được SAP mô tả, natural person và employment có các BP roles/instances liên quan; vì vậy một BP number đơn lẻ không tự thay mọi identifier nhân sự. [SAP – New Employee Business Partner Model in S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/62043611cb88432188be5d52b810953f/947522c6bb2e495589c82ed71bdf0c35.html).

Ở S/4HANA Cloud Public Edition, worker và work agreement cũng cần được đọc đúng; SAP có tài liệu nêu personnel number được tạo khi worker có work agreement trong tình huống được mô tả. [SAP KBA 3365250 – Manage Workforce: Personnel Number Missing from BP](https://userapps.support.sap.com/sap/support/knowledge/en/3365250).

Bài không yêu cầu tạo BP hoặc PERNR giả cho NV-07. Bảng mapping cần có cột đúng với model thật và trạng thái đã được xác nhận.

### 3.4. Khóa cross-system phải có namespace

Một mã NV-07 ở HR test không phải tự cùng người với NV-07 ở HR production hoặc một tenant khác. Ghi ít nhất source system/instance, loại entity và source identifier trong khóa logic. Đích cũng cần system/client/entity cùng key phù hợp.

Ví dụ khái niệm:

```text
Khóa định danh nguồn =
  hệ thống nguồn + instance + loại đối tượng + định danh ổn định

Khóa định danh đích =
  hệ thống đích + client/tenant + loại đối tượng + định danh đích
```

Không dùng chuỗi này như khóa API chuẩn nếu interface có schema khác. Nó là yêu cầu chống nhầm namespace trong tài liệu thiết kế.

## 4. Phân biệt tổ chức HR, company code và cost center

### 4.1. Đơn vị A/B không tự là company codes

Department, business unit, division hoặc organizational unit biểu diễn cơ cấu theo mô hình HR. Company code phục vụ phạm vi kế toán của tổ chức. Trong HR-07, **A và B cùng thuộc NS01**; không tạo company code mới chỉ vì đổi A→B.

Nếu HR dùng trường Company/Legal Entity, cần xác định mapping sang company code theo kịch bản. Không suy mọi field tên “company” luôn là một pháp nhân kế toán cùng code, và không gán Division thành company code chỉ vì một tài liệu giao diện cũ từng làm vậy.

### 4.2. Department và cost center có mục đích khác nhau

Department trả lời thuộc đơn vị tổ chức nào; cost center trả lời nơi chịu chi phí trong phạm vi controlling. Một department có thể sử dụng nhiều cost centers, hoặc một cost center có thể được dùng theo chính sách cho nhiều đơn vị. Không áp một-một cho mọi hệ thống.

HR-07 đặt quan hệ cụ thể A→CC-A và B→CC-B trong hai khoảng được cho. Đây là dữ kiện của ca, không phải lý do tạo một rule toàn doanh nghiệp “department code=cost center code”.

### 4.3. Cost center cần khóa đủ phạm vi

Trong SAP, cost center phải được đọc cùng controlling area và thời gian hiệu lực phù hợp; company code và các điều kiện sử dụng cũng cần được kiểm theo master và nghiệp vụ. Mã mô tả CC-B không đủ xác định một record đích nếu nhiều controlling areas có cùng local cost center key.

Bảng mapping kỹ thuật phải ghi mã cost center thực, controlling area thực, company code liên quan, validity và status/usage checks. Không chỉ lookup theo description “Đơn vị B”.

### 4.4. Master assignment khác transaction account assignment

Employee có master/default cost center B từ16/07 không có nghĩa mọi transaction gửi sau16/07 đều dùng B. Một phiếu OT ngày14/07 hoặc một khoản có assignment riêng cần được xử lý theo ngày/nguồn của nghiệp vụ.

Nếu payroll có cost distribution, time-derived assignment hoặc một nguồn override được hỗ trợ, cần xác định thứ tự ưu tiên. Không mặc định employee current cost center luôn thắng mọi dữ liệu đã duyệt khác.

SAP mô tả posting payroll có thể lấy thông tin từ organizational assignment, time data và cost distribution theo cơ chế liên quan. Vì vậy, đối chiếu mapping phải xác định nguồn account assignment thực được dùng, không chỉ master cost center hiện tại. [SAP – Posting-Relevant Information from Master Data, Time Data and Organizational Management](https://help.sap.com/docs/ERP_HCM/e09772d353c6445c8cef2d8cbff5c0b0/b418dd5321e8424de10000000a174cb4.html?q=401).

## 5. Chia bảng ánh xạ thành các lớp dễ kiểm soát

Không nên đặt mọi thứ vào một dòng “NV-07 → B → CC-B”. Dòng đó trộn danh tính ổn định với phân công thay đổi theo thời gian và không cho biết key nào thuộc hệ thống nào.

Một bộ thiết kế có thể gồm bốn bảng liên quan dưới đây. Đây là **mô hình tài liệu thiết kế**, không phải bốn bảng chuẩn SAP cần tự tạo trong database.

### 5.1. Bảng định danh nhân viên

| Cột cần có | Mục đích |
|---|---|
| Source system/instance | Phân biệt namespace và môi trường |
| Person business key | Nhận diện người theo nguồn chuẩn |
| Employment/assignment key | Tách các quan hệ làm việc nếu mô hình có |
| Source user identifier | Tham chiếu user trong model nguồn, khác login label nếu cần |
| Login account | Identity dùng đăng nhập, có thể thay đổi/vô hiệu hóa |
| Target system/client | Chỉ đúng nơi nhận |
| Target entity model | Personnel assignment, workforce person, work agreement, BP role hoặc loại phù hợp |
| Target keys | Các IDs thực đã được tạo/ghép |
| Mapping status | Chờ xác nhận, đã triển khai, lỗi hoặc hết phạm vi sử dụng |
| Provenance | Nguồn tạo, migration/replication run, người xác nhận và ngày |

Một person/employment có thể liên hệ nhiều technical identifiers theo model; phải ghi cardinality và ý nghĩa. Không ép mọi key vào một trường “SAP ID”.

SAP có employee key mapping trong kịch bản EC–SAP HCM for S/4HANA để liên hệ person/employment và personnel numbers, đồng thời tránh tạo personnel number mới không cần thiết khi replication tiếp. Chỉ dùng công cụ và quy trình chuẩn của kịch bản đã chọn; không sửa trực tiếp một key mapping table từ tài liệu chưa được xác minh. [SAP – Updating the Employee Key Mapping Table](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/updating-employee-key-mapping-table).

### 5.2. Bảng mapping đối tượng và giá trị

| Cột | Ý nghĩa |
|---|---|
| Mapping domain | Legal entity/company code, org unit hoặc cost center |
| Source entity/field | Field/API/object thực của nguồn |
| Source scope/key | Mã và phạm vi tổ chức/hệ thống của giá trị nguồn |
| Target entity/field | Field/object thực của đích |
| Target scope/key | Company code/controlling area và target key cần thiết |
| Valid from/to | Khoảng mapping được phê duyệt |
| Transformation | Direct copy, lookup, format hoặc quy tắc đã duyệt |
| Lookup/master owner | Ai duy trì và nguồn master có thẩm quyền |
| Failure rule | Reject/hold/exception; không tự fallback tùy ý |
| Version/evidence | Phiên bản, yêu cầu thay đổi, phê duyệt và kết quả thử |

Bảng chỉ có source code/target code có thể phục vụ lookup đơn giản, nhưng chưa đủ để đánh giá hiệu lực, ambiguity, nguồn chuẩn và lỗi phụ thuộc.

### 5.3. Bảng phân công theo hiệu lực

| Cột | Vì sao cần |
|---|---|
| Person/employment reference | Giữ đúng một người/quan hệ làm việc |
| Source assignment reference | Liên hệ quyết định hoặc record nguồn |
| Effective from/to | Chọn đúng phân công tại ngày nghiệp vụ |
| Org unit | Đơn vị theo HR |
| Company/legal entity reference | Phạm vi employment/kế toán theo mapping |
| Cost center reference | Mapping đủ khóa đến đích |
| Approver/responsibility reference | Người hoặc quan hệ phụ trách theo dữ kiện |
| Version/status | Phê duyệt, pending, đã gửi/ghi hoặc ngoại lệ |
| Source decision | TD-07/DC-07 và traceability liên quan |

Không dùng một dòng current assignment để thay toàn bộ lịch sử. Nếu integration chỉ truyền current state, cần xác nhận nó có đáp ứng điều chuyển giữa kỳ và hồi tố hay không. Thiếu lịch sử phải được xử lý trong thiết kế, không đoán lại từ department hôm nay.

### 5.4. Bảng liên kết giao dịch và chứng từ

| Cột | Mục đích |
|---|---|
| Business event/document key | TD-07, DC-07, TS-A/TS-B hoặc OT-07 tùy luồng |
| Employee reference | NV-07 được resolve sang keys đúng |
| Work/service date hoặc period | Ngày dùng để xác định assignment |
| Approval reference/status | Đầu vào có thẩm quyền |
| Resolved assignment | Khoảng A/B và mapping version đã dùng |
| Target transaction/reference | L-07, RET-07 hoặc document kỹ thuật phù hợp |
| Posting date/period | Tách khỏi ngày làm việc |
| Amount/currency | Giá trị cần đối chiếu nếu là giao dịch tiền |
| Processing state/correlation | Hold, thành công, correction và message IDs |
| Duplicate decision | Business event đã được xử lý hay chưa theo cơ chế hỗ trợ |

Business event key khác transport message ID. Gửi bù DC-07 có thể có message ID mới nhưng vẫn là cùng quyết định. Không tạo employee mới chỉ vì transport reference khác.

## 6. Định nghĩa từng quy tắc chuyển đổi

### 6.1. Direct copy phải có căn cứ

Nếu source/target được thiết kế cùng mã, có thể copy sau khi kiểm kiểu dữ liệu, độ dài, case, khoảng trắng, leading zeros và phạm vi. “Nhìn giống” không phải hợp đồng dữ liệu.

NS01 có bốn ký tự nhưng không tự chứng minh company code NS01 đã được cấu hình ở một S/4HANA client cụ thể. Phải xác nhận record đích và mapping của kịch bản.

### 6.2. Lookup phải cho kết quả đúng trong ngữ cảnh

```text
mapping domain
+ source system/instance
+ source object key
+ company/controlling context khi cần
+ ngày nghiệp vụ
→ đúng một target value đủ điều kiện
```

Không có kết quả thì tạo exception/hold theo thiết kế. Nhiều kết quả mâu thuẫn thì báo ambiguity, không chọn dòng đầu tiên.

Nếu hai target cost centers là phân bổ phần trăm có chủ đích, cần cấu trúc cost distribution, tỷ lệ và rule riêng. Không nhét hai mã vào một field rồi gọi đó là lookup đơn trị.

### 6.3. Chuẩn hóa không được làm mất ý nghĩa khóa

- Giữ mã như chuỗi khi leading zeros thuộc identity.
- Không tự bỏ dấu gạch nối, phần đầu hoặc uppercase mọi identifier nếu chưa có rule.
- Chỉ cắt chuỗi khi format và cơ chế adapter đã được xác nhận.
- Không dùng description dịch sang ngôn ngữ khác làm key.
- Giữ raw source value và resolved value khi cần trace.

Nếu mã 0000012345 bị chuyển thành số 12345 trong bảng tính, cách thêm zeros phải dựa trên target key thật và rule được duyệt. Không đổi tất cả mã thành số vì “cost center chỉ là số”.

### 6.4. Cost center Code và External Object ID phải nhất quán

Một số kịch bản replication phân biệt Code/externalCode và External Object ID của cost center trong Employee Central. Khi chọn external object ID cho chiều master S/4HANA→EC, chiều employee assignment trở lại cũng phải dùng đúng key.

SAP mô tả tham số USE_EXTERNAL_COST_CENTER trong integration flow cụ thể và việc dùng nhất quán khóa External Object ID hoặc Code tương ứng. Không đổi tham số một chiều mà bỏ chiều còn lại. [SAP – Configuring the Integration Flow for Cost Center Replication](https://help.sap.com/docs/successfactors-employee-central-integration-to-business-suite/replicating-cost-centers-from-sap-s-4hana-on-premise-to-employee-central/configuring-integration-flow-for-cost-center-replication).

Ghi field nguồn thật trong mapping. Tên cột “Cost Center ID” không đủ nếu hai nhóm triển khai hiểu nó là hai trường khác nhau.

### 6.5. Format ghép khóa là quy tắc theo kịch bản

SAP khuyến nghị trong một số tích hợp EC–S/4HANA dùng key ghép controlling area 4 ký tự và cost center 10 ký tự, cùng cơ chế mapping nếu không dùng format đó. Đây là quy tắc của package/model được mô tả, không phải lý do tự biến mọi CC-A/CC-B thành chuỗi 14 ký tự. [SAP – Recommended Format of Cost Center Keys](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EC_S4_HCM_INTEGRATION/ff6b495d894a4685accf7e4bfa75da1b/dee995cd083a493680dcfdf9cc6ed4ac.html).

Bài giữ CC-A/CC-B là labels nghiệp vụ. Technical controlling area và local keys phải xác nhận ở môi trường triển khai. Không gán NS01 làm controlling area chỉ vì đó là company label.

### 6.6. Explicit mapping có thể ưu tiên hơn format

Nếu integration có key mapping và fallback format, đọc thứ tự quyết định. Một mapping row cũ có thể làm key resolve khác kết quả người kiểm tự tách chuỗi.

SAP mô tả thứ tự tìm mapping rồi mới xử lý format trong logic cost center của một kịch bản S/4HANA. Cần đối chiếu đúng logic/version trước khi nói adapter cắt sai. [SAP – Standard Logic for Determining Cost Centers](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/standard-logic-of-sap-s-4hana-system-for-determining-cost-centers?locale=en-US).

Không thêm mapping row chồng mà chưa biết cấu hình runtime ưu tiên. Bảng thiết kế phải liên hệ đúng nguồn đang được dùng.

## 7. Mapping có thời gian: tách hiệu lực và xử lý

### 7.1. Hai trục thời gian

**Thời gian nghiệp vụ** cho biết giá trị đúng từ khi nào. **Thời gian xử lý** cho biết khi nào message được tạo, nhận, ghi hoặc sửa.

Trong HR-07:

- DC-07 được duyệt 13/07.
- Phân công B có hiệu lực từ 00:00 ngày 16/07.
- OT-07 là công ngày 14/07, xác nhận 05/08, duyệt bổ sung 06/08.
- Delta được ghi sổ tháng 8.

Không dùng 13/07 làm ngày bắt đầu B; không dùng 06/08 để chuyển OT ngày 14/07 sang B.

### 7.2. Inclusive dates và khoảng nửa mở

HR-07 cho ngày kết thúc **đến hết ngày**. Có thể dùng mô hình kiểm tra nửa mở:

```text
NV-07/A: [01/07/2026 00:00, 16/07/2026 00:00)
NV-07/B: [16/07/2026 00:00, 01/09/2026 00:00)
Timezone nghiệp vụ: Việt Nam
```

Đây là mô hình kiểm tra, không yêu cầu mọi SAP object lưu datetime như vậy. Với effective-start/end dates, chuyển theo schema và inclusive/exclusive semantics đã xác nhận. Không tự trừ một ngày hoặc một giây trên mọi field.

### 7.3. Chọn assignment tại ngày d

Pseudocode khái niệm:

```text
resolve_assignment(employee, d):
  chọn records đã được chấp nhận của đúng employee/employment
  giữ record có valid_from <= d <= valid_to theo date semantics đã xác định

  nếu không có: báo gap, không lấy current assignment thay thế
  nếu nhiều records mâu thuẫn: báo overlap/ambiguity
  nếu đúng một:
    resolve org/company/cost-center mappings
    kiểm master đích tại ngày cần sử dụng
    trả assignment, mapping version và source decision
```

Đây không phải code hoặc business rule chuẩn SAP. Triển khai bằng công cụ được hỗ trợ, có các điều kiện status/employment và hiệu lực thực của landscape.

### 7.4. Kiểm ranh giới và record tương lai

Đọc 15/07, 16/07, 31/08 và hai bên 00:00 nếu interface dùng timestamp. Chỉ xem 31/07 có thể thấy B đúng nhưng bỏ gap hoặc overlap ở ngày chuyển.

Nếu một future record sau 16/07 khôi phục A do snapshot cũ, current state sau một replication có thể đúng tạm thời. Cần đọc timeline và những thay đổi đã lập lịch.

### 7.5. Sửa mapping không tự sửa mọi giao dịch cũ

Xác định records/messages/events đã dùng mapping sai và trạng thái downstream. Nếu còn staging/hold, xử lý lại theo chức năng; nếu đã ghi và trả lương, cần correction/retro thích hợp.

Không sửa journal hoặc cost center trực tiếp trong database để làm như lỗi chưa từng xảy ra. Lưu mapping version, quyết định sửa và các reference chịu ảnh hưởng.

## 8. Bảng ánh xạ logic cho HR-07

### 8.1. Dữ kiện có sẵn và ô kỹ thuật cần xác nhận

NS01 dùng giờ Việt Nam, VND. NV-07 vào làm 01/07/2026 theo TD-07, login U-07. DC-07 duyệt 13/07, chuyển A/CC-A sang B/CC-B từ 00:00 ngày 16/07. Hai đơn vị cùng NS01.

Ca không cung cấp person-id-external, employment ID, PERNR, workforce ID, BP ID, controlling area hoặc local cost center keys thật. Các ô dưới đây cần xác nhận, không phải records đã được tạo:

| Khái niệm nguồn | Đã biết | Đích cần mapping | Trạng thái thiết kế |
|---|---|---|---|
| Công ty nghiệp vụ | NS01 | Legal entity/company code của kịch bản | Xác nhận technical entity, client và code |
| Nhân viên | NV-07 | Person/workforce/employee key | Giữ một người; technical IDs cần readback |
| Login | U-07 | Identity/user mapping nếu có | Không suy bằng PERNR/BP |
| Đơn vị | A | Organizational object/field | Không suy company code mới |
| Đơn vị | B | Organizational object/field | Hợp lệ từ 16/07 theo ca |
| Nơi chịu phí | CC-A | Controlling area + local cost center | Kiểm master và mapping |
| Nơi chịu phí | CC-B | Controlling area + local cost center | Nhánh lỗi: chưa có ở đích khi nhận DC-07 |
| Người duyệt công | QL-A/QL-B | Responsibility/workflow identities | Không tự coi là line manager |

Khi dùng ở môi trường thử cụ thể, điền technical keys và xác nhận runtime trước gửi. Bảng logic không đủ để tự deploy khi còn ô kỹ thuật chưa xác minh.

### 8.2. Identity map ổn định

| Person business key | Login được giao | Quyết định | Kết quả phải giữ |
|---|---|---|---|
| NV-07 | U-07 | TD-07 | Một nhân viên trong scope |
| NV-07 | U-07 | DC-07 | Cùng nhân viên, không tạo danh tính thứ hai |

Không tạo NV-07/B thành employee mới. NV-07/A và NV-07/B là khóa hồ sơ phân công được cho, phân biệt hai time slices của cùng người.

Replay TD-07/DC-07 cùng mã và nội dung vẫn giữ một nhân viên. Cần kiểm business keys và target key mapping; report distinct che trùng không chứng minh dữ liệu không trùng.

### 8.3. Assignment map

| Assignment | Person | Từ ngày | Đến hết ngày | Công ty nghiệp vụ | Đơn vị | Cost center label | Duyệt công |
|---|---|---|---|---|---|---|---|
| NV-07/A | NV-07 | 01/07/2026 | 15/07/2026 | NS01 | A | CC-A | QL-A |
| NV-07/B | NV-07 | 16/07/2026 | 31/08/2026 | NS01 | B | CC-B | QL-B |

Ở runtime, company code/cost center keys được resolve từ mapping đã duyệt, không thay bằng descriptions nếu interface yêu cầu identifiers khác.

Current CC-B ngày 31/07 không thay bằng chứng history hai khoảng. Không xóa A hoặc đổi start date tùy ý vì employee hiện thuộc B.

### 8.4. Reference integrity phải đạt

- Person/employment target resolve duy nhất theo model.
- Company code phản ánh cùng NS01 cho cả A/B theo mapping được duyệt.
- Organizational objects A/B tồn tại đúng loại và hiệu lực.
- Cost centers đủ controlling/company context và validity.
- QL-A/QL-B resolve đúng nhiệm vụ duyệt công; không tự ghi vào manager field.
- Các luồng cùng hiểu một cost center key, không mỗi nơi dùng một field EC khác nhau.
- Không fallback im lặng sang CC-A khi thiếu CC-B.
- Runtime version và readback khớp thiết kế đã ký.

## 9. MAP-07: thiếu cost center ở đích và cách giữ dữ liệu không sai

### 9.1. Phân biệt bốn tình huống gần giống

| Hiện tượng | Bản chất cần kiểm | Cách xác minh |
|---|---|---|
| Không có mapping từ CC-B nguồn | Thiếu hoặc sai bảng/lookup mapping | Tìm domain, source scope/key, hiệu lực và runtime version |
| Có mapping nhưng target cost center chưa tồn tại | Thiếu master/reference ở nơi sử dụng | Đọc đúng system/client, controlling area/key và ngày |
| Có master nhưng không dùng được tại ngày cần | Sai validity, company context hoặc điều kiện sử dụng | Đọc master và validation theo nghiệp vụ |
| Tất cả dữ liệu hợp lệ nhưng user không thao tác được | Có thể là authorization, workflow hoặc trạng thái khác | Đọc lỗi và quyền của đúng app; không đổi mapping theo suy đoán |

HR-07 cho rõ nhánh lỗi: **hệ thống đích chưa có CC-B khi nhận DC-07**. Không tự đổi thành lỗi sai password hoặc lỗi tỷ giá. Tuy vậy, khi tái hiện trong môi trường thật, phải ghi technical key đích cụ thể chưa có để biết lỗi nằm ở bước nào.

### 9.2. Trạng thái kiểm soát của hồ sơ

Dữ kiện yêu cầu:

1. Ghi ngoại lệ **MAP-07**.
2. Chặn chốt lương **cho hồ sơ NV-07**.
3. Không tự đưa toàn bộ tháng về CC-A.
4. Đồng bộ CC-B.
5. Gửi bù DC-07.
6. Chạy lại và đối chiếu hai khoảng ngày.
7. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.

MAP-07 là mã ngoại lệ nghiệp vụ của ca, không phải mã lỗi chuẩn SAP được mặc định có sẵn. Cờ chặn cũng cần được hiện thực trong workflow/validation/cơ chế vận hành của giải pháp được triển khai; không viết như thể mọi tenant tự có nút MAP-07.

Phạm vi chặn được giao là hồ sơ này. Không tự dừng mọi payroll của NS01 hoặc bỏ chặn bằng quyền admin khi chưa hoàn tất đối chiếu.

### 9.3. “Đồng bộ CC-B” phải theo nguồn chuẩn đã chọn

Nếu S/4HANA là nguồn cost center và HR nhận bản sao, kiểm record nguồn, phạm vi extraction, mapping external key và đường sang nơi thiếu dữ liệu. Nếu đích lỗi là hệ thống phụ, đồng bộ từ nguồn master có thẩm quyền đến đúng nơi đó.

Không tạo độc lập hai master “CC-B” khác nhau ở hai nơi để hết lỗi mà không có cross-reference. Cũng không đổi chiều sở hữu cost center chỉ vì một message employee đã đến trước message master.

Một sơ đồ phụ thuộc khái niệm:

```mermaid
flowchart TD
  C[Company và controlling context được xác nhận] --> K[Cost center master hợp lệ]
  K --> M[Key mapping đúng và có hiệu lực]
  P[Employee identity mapping ổn định] --> A[Phân công nhân viên theo ngày]
  O[Organizational objects hợp lệ] --> A
  M --> A
  A --> T[Công và payroll inputs]
  T --> J[Chứng từ chi phí]
```

Sơ đồ không bắt mọi integration chạy tuần tự bằng tay. Nó cho biết điều kiện dữ liệu phải có trước khi bước tiêu thụ được chấp nhận.

### 9.4. Quy trình sửa và gửi bù có thể kiểm

| Bước | Bằng chứng cần đọc | Expected result |
|---|---|---|
| Nhận lỗi | DC-07, identity, payload key CC-B và target context | Xác định đúng hồ sơ/record bị lỗi |
| Lập ngoại lệ | MAP-07 và trạng thái chặn | NV-07 không được chốt khi chưa resolve |
| Sửa phụ thuộc | Master/replication CC-B từ nguồn được giao | Cost center đích hợp lệ cho khoảng B |
| Kiểm mapping | Source field và resolved target key | Không còn key mơ hồ hoặc sai context |
| Gửi bù | Cùng quyết định DC-07, correlation mới nếu có | Không tạo employee mới |
| Xử lý lại | Application result và readback | Hai khoảng A/B đúng, không hở/chồng |
| Xác nhận | HR cùng kế toán ký | Đủ điều kiện bỏ chặn theo ca |
| Bỏ chặn | Actor, thời gian, reference | Chỉ sau các xác nhận bắt buộc |

Thành công của master replication không thay employee readback. Thành công của employee update không thay việc cost center được dùng đúng trên payroll/journal. Mỗi bước cần bằng chứng đủ cho kết luận tương ứng.

### 9.5. Những phương án phải bác

**Giữ CC-A cho cả tháng.** Tổng chi phí có thể vẫn đúng nhưng CC-B không có chi phí đúng; việc này che mất dependency thiếu CC-B.

**Tạo NV-07 mới để xử lý phần B.** Làm sai identity, có nguy cơ lương, account hoặc headcount trùng.

**Đổi company code để cost center được nhận.** Trái dữ kiện A/B cùng NS01 và có thể tạo hậu quả employment/kế toán ngoài phạm vi.

**Mở quyền rộng cho người gửi.** Không tạo target master còn thiếu và có thể gây thêm rủi ro quyền.

**Bỏ chặn từ ACK middleware.** ACK chỉ chứng minh một mức tiếp nhận. Cần application outcome, timeline readback và chữ ký HR+kế toán.

## 10. Kiểm replay và cập nhật không nhân bản dữ liệu

### 10.1. Ba loại khóa phải giữ riêng

| Loại khóa | Ví dụ HR-07 | Vai trò |
|---|---|---|
| Identity key | NV-07 và mapping đến employee/workforce đích | Chọn đúng người |
| Business event key | TD-07, DC-07, OT-07 | Phân biệt quyết định/nghiệp vụ |
| Transport/process reference | Message ID, run ID, correlation thực | Theo dõi một lần gửi/xử lý |

Replay cùng DC-07 với cùng nội dung là gửi lại cùng nghiệp vụ, không phải tạo một quyết định chuyển B thứ hai. Thay đổi nội dung của cùng reference cần chính sách version/correction rõ; không tự coi payload khác là duplicate hợp lệ hoặc silent update.

### 10.2. Kết quả replay bắt buộc của HR-07

- TD-07 hoặc DC-07 cùng mã/nội dung không tạo thêm nhân viên.
- Hai assignment intervals vẫn đúng.
- OT-07 phát lại không tạo thêm RET-07 hoặc chi phí/khoản chi thứ hai.
- Thông báo BK-RET-07 phát lại không tạo payment mới.

Không giả định “upsert” ở mọi API tự bảo đảm các kết quả này. Upsert có thể chỉ bảo vệ một entity key, trong khi business action phát sinh bảng lương hoặc lệnh chi có keys khác. Cần kiểm cả record và side effects.

### 10.3. Replay khác với correction có nội dung mới

Nếu DC-07 thực sự được sửa ngày hoặc target theo quyết định mới, giữ version/source decision và tập records bị ảnh hưởng. Không ghi đè bằng replay cũ sau correction mới mà không có quy tắc thứ tự/hiệu lực.

Nếu một message đến trễ, dùng effective data và processing logic phù hợp. Không chọn “message đến sau luôn đúng” cho mọi record, vì payload cũ có thể đến muộn sau một bản cập nhật mới hơn.

### 10.4. Kiểm khi timeout

Một timeout không cho biết chắc đích chưa ghi. Trước retry hoặc tạo mới, tra business key, application status, key mapping và request logs phía nhận. Nếu đã ghi, xử lý xác nhận/trạng thái theo kênh hỗ trợ; không đổi source ID để ép tạo bản ghi mới.

Lưu attempt/correlation để điều tra, nhưng đừng dùng attempt count làm số employee hoặc số khoản chi. Những tổng đó phải dựa vào business identity và trạng thái hợp lệ.

## 11. Truy mapping đến công và chi phí tháng 7 của HR-07

### 11.1. Đầu vào đã duyệt

Lịch giả lập là thứ Hai đến thứ Sáu, 8 giờ/ngày. Giờ thường và phép có lương cùng mức 50.000 VND/giờ. Làm thêm đã duyệt trả trọn 75.000 VND/giờ, nằm ngoài giờ thường. Đây là các mức dùng trong ca thực hành, không phải công thức trả lương pháp lý cho một doanh nghiệp thực tế.

Ngày 09/07, NV-07 nghỉ 8 giờ phép có lương. Số dư phép đầu tháng 16 giờ, cuối tháng 8 giờ. Khoản phụ cấp một lần 200.000 VND thuộc B. Đầu vào được duyệt lúc **18:00 ngày 31/07**:

| Bảng công | Phân công theo thời gian | Cost center | Giờ thường | Giờ phép có lương | Giờ làm thêm | Phụ cấp, VND |
|---|---|---|---:|---:|---:|---:|
| TS-A | NV-07/A | CC-A | 80 | 8 | 0 | 0 |
| TS-B | NV-07/B | CC-B | 96 | 0 | 4 | 200.000 |

Bốn giờ làm thêm ban đầu diễn ra ngày 21/07 và thuộc B. QL-A, QL-B duyệt công trong phạm vi được giao; dữ kiện này không tự biến họ thành người quản lý trực tiếp trong mọi mô hình nhân sự của hệ thống.

Một bảng công đã duyệt cần giữ reference, nhân viên, ngày công hoặc khoảng ngày, loại giờ, số giờ, đơn vị và trạng thái. Khi dữ liệu được tổng hợp thành TS-A/TS-B, phải còn đường truy về ngày gốc để kiểm assignment. Chỉ có một dòng tổng tháng và cost center hiện tại thì không đủ giải thích điều chuyển giữa kỳ.

### 11.2. Không phân bổ theo tỷ lệ ngày lịch

Chi phí đi từ các giờ và khoản đã duyệt, kết hợp với phân công có hiệu lực. Không chia 9.700.000 theo tỷ lệ 15/31 và 16/31 chỉ vì nhân viên chuyển đơn vị giữa tháng. Ca đã cho số giờ, phép, làm thêm và phụ cấp cụ thể; tỷ lệ ngày lịch không tái tạo được kết quả đúng.

~~~text
Giờ thường                = 80 + 96 = 176 giờ
Phép có lương             = 8 giờ
Giờ theo lịch             = 176 + 8 = 184 giờ
Làm thêm ban đầu          = 4 giờ, ngoài 184 giờ theo lịch
Số dư phép cuối tháng     = 16 − 8 = 8 giờ
~~~

Không gọi 184 giờ là toàn bộ giờ thực làm: trong đó có 8 giờ phép có lương. Không đưa 4 giờ làm thêm vào 184 giờ rồi trả thêm một lần đơn giá thường. Mức 75.000 VND/giờ trong ca là mức làm thêm đầy đủ được giao.

Phép kiểm giờ giúp phát hiện lỗi mapping loại thời gian. Nếu phép ngày 09/07 bị chuyển thành giờ thường, tổng tiền có thể vẫn bằng nhau do cùng đơn giá, nhưng số dư phép và loại đầu vào đã sai. Nếu mapping department đúng mà loại giờ sai, không được kết luận toàn bộ đối chiếu nghiệp vụ đã đạt.

### 11.3. Tính chi phí theo từng khoảng phân công

~~~text
CC-A = (80 + 8) × 50.000
     = 4.400.000 VND

CC-B = 96 × 50.000 + 4 × 75.000 + 200.000
     = 4.800.000 + 300.000 + 200.000
     = 5.300.000 VND

Tổng L-07 = 4.400.000 + 5.300.000
          = 9.700.000 VND
~~~

Phép ngày 09/07 thuộc A/CC-A vì ngày đó nằm trong khoảng A. Làm thêm ngày 21/07 thuộc B/CC-B. Phụ cấp một lần được giao cho B nên thuộc CC-B. Không lấy assignment hiện tại ngày chạy lương để thay toàn bộ lịch sử của tháng.

Nếu hệ thống dồn cả 9.700.000 về CC-B theo current assignment ngày 31/07, tổng vẫn đúng nhưng 4.400.000 đã sai nơi chịu phí. Nếu che MAP-07 bằng CC-A cho toàn tháng, tổng cũng đúng nhưng 5.300.000 thuộc B bị sai. Điều kiện đạt phải bao gồm từng cost center và tổng chung.

Một bảng đối chiếu tối thiểu:

| Thành phần | Reference đầu vào | Căn cứ chọn assignment | Cost center | Chi phí, VND |
|---|---|---|---|---:|
| Giờ thường phần A | TS-A | Ngày công thuộc khoảng A | CC-A | 4.000.000 |
| Phép có lương | TS-A, ngày 09/07 | A có hiệu lực ngày 09/07 | CC-A | 400.000 |
| Giờ thường phần B | TS-B | Ngày công thuộc khoảng B | CC-B | 4.800.000 |
| Làm thêm ban đầu | TS-B, ngày 21/07 | B có hiệu lực ngày 21/07 | CC-B | 300.000 |
| Phụ cấp một lần | Khoản 200.000 đã giao cho B | Quy tắc khoản phụ cấp của ca | CC-B | 200.000 |

Không tự suy rằng mọi khoản thu nhập đều phải chọn cost center theo cùng một trường. Với ca này, các căn cứ đã được nêu rõ. Trong triển khai thật, cần ghi nguồn account assignment cho từng loại đầu vào và thứ tự ưu tiên nếu có nhiều nguồn.

### 11.4. Đối chiếu tới chứng từ kế toán

| Reference | Ngày ghi sổ | Tác động được giao | Số tiền, VND |
|---|---|---|---:|
| JL-07-A | 31/07 | Nợ chi phí CC-A, Có lương phải trả | 4.400.000 |
| JL-07-B | 31/07 | Nợ chi phí CC-B, Có lương phải trả | 5.300.000 |

Bảng dùng nhãn tài khoản nghiệp vụ của HR-07. Ca không cung cấp số tài khoản G/L, document type hoặc posting key thực tế; không tự đặt số rồi gọi đó là cấu hình SAP chuẩn.

Khi đọc chứng từ, kiểm company code kỹ thuật đã được ánh xạ, account assignment, cost center, posting date, amount, currency và reference liên hệ L-07. Mức chi tiết hiển thị phải theo quyền được cấp. Nếu FI tổng hợp nhiều nguồn hợp lệ vào một dòng, cần bảng nối hoặc nguồn truy vết chứng minh tổng đó được tạo từ đúng các đầu vào.

Không bắt FI luôn có một dòng cá nhân cho mỗi assignment nếu thiết kế posting có summarization hợp lệ. Tuy nhiên, thiết kế tổng hợp không được làm mất khả năng giải thích vì sao CC-A có 4.400.000 và CC-B có 5.300.000. Người đối chiếu phải nối được số liệu nguồn tới số liệu ghi sổ mà không nhân đôi tổng.

### 11.5. Mapping cost center không quyết định mọi cấu hình lương và tài khoản

CC-A/CC-B đúng chưa chứng minh loại thu nhập, wage type, symbolic account hoặc G/L account đúng. Ngược lại, expense account đúng nhưng cost center sai vẫn không đạt.

Phạm vi chính của bài là employee, tổ chức, company code và cost center. Khi truy chứng từ có thể phải đọc thêm cấu hình lương–tài khoản liên quan, nhưng không sửa lỗi account determination bằng cách đổi employee master hoặc chuyển nhân viên sang công ty khác.

Sau khi sửa mapping, chứng từ đã ghi sổ không tự đổi theo bảng mới. Cần xác định giao dịch bị ảnh hưởng và quy trình điều chỉnh được phê duyệt. Giữ riêng bằng chứng cấu hình đã sửa với bằng chứng nghiệp vụ đã được xử lý lại hoặc điều chỉnh.

## 12. OT-07: giữ ngày làm việc gốc và kỳ ghi sổ riêng

### 12.1. Hai mốc thời gian phục vụ hai câu hỏi

Ngày 05/08, QL-A xác nhận **OT-07 gồm 2 giờ làm ngày 14/07** bị bỏ sót. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố. NV-07 đang thuộc B ở thời điểm xử lý, nhưng ngày 14/07 vẫn thuộc A.

| Yếu tố | Giá trị của HR-07 |
|---|---|
| Nhân viên | NV-07, cùng danh tính với L-07 |
| Nghiệp vụ nguồn | OT-07 |
| Ngày làm việc | 14/07/2026 |
| Phân công có hiệu lực tại ngày làm | NV-07/A |
| Cost center chịu phí | CC-A |
| Ngày QL-A xác nhận | 05/08 |
| Ngày HR duyệt bổ sung | 06/08 |
| Bảng bổ sung | RET-07 |
| Phần chênh | 2 × 75.000 = 150.000 VND |
| Kỳ ghi sổ phần chênh | Tháng 8 |

Ngày làm việc trả lời câu hỏi “phân công nào chịu khoản công này?”. Ngày ghi sổ trả lời câu hỏi “phần chênh đi vào kỳ kế toán nào?”. Không dùng một ngày thay cả hai.

Phương án đưa 150.000 sang CC-B vì chạy ngày 06/08 phải bị bác. Mapping phải giải được assignment ngày 14/07 hoặc dùng reference lịch sử đã được xác nhận trong thiết kế, đồng thời giữ ngày ghi sổ tháng 8.

### 12.2. Giữ L-07 đã khóa, chỉ ghi phần chênh

L-07 đã khóa ở mức 9.700.000. RET-07 chỉ ghi thêm 150.000, không ghi lại toàn bộ lương tháng 7 như một nghĩa vụ mới và không sửa trực tiếp bảng đã khóa.

| Reference | Ngày | Kết quả |
|---|---|---|
| RET-07 | 06/08 | Phần chênh lương 150.000 |
| JL-RET-07 | 06/08 | Nợ chi phí CC-A, Có lương phải trả 150.000 |
| CHI-RET-07 | Theo quy trình chi bổ sung | Một dòng NV-07, 150.000 |
| BK-RET-07 | 07/08 | Nợ lương phải trả, Có tiền gửi 150.000 |

Nếu bảng phân công chỉ còn dòng B hiện tại, không giải quyết bằng cách mở lại A thành phân công hiện tại. Cần giữ hoặc khôi phục khả năng đọc lịch sử theo nguồn được phép, sau đó resolve ngày gốc đúng quy trình.

Replay OT-07 cùng reference và nội dung không tạo RET-07 thứ hai, không tăng thêm chi phí và không tạo khoản chi thứ hai. Replay thông báo BK-RET-07 cũng không tạo một lệnh trả tiền mới. Phải kiểm các tác động nghiệp vụ này, không chỉ số dòng trong bảng nhận message.

### 12.3. Đối chiếu hai cách nhìn báo cáo

| Góc nhìn | Kết quả đúng |
|---|---|
| Theo kỳ ghi sổ | Tháng 7: 9.700.000; tháng 8: 150.000 |
| Theo tháng làm việc sau hồi tố | CC-A: 4.550.000; CC-B: 5.300.000 |
| Tổng chi phí cùng phạm vi sau hồi tố | 9.850.000 |

~~~text
CC-A sau hồi tố = 4.400.000 + 150.000 = 4.550.000
CC-B sau hồi tố = 5.300.000
Tổng            = 9.850.000 VND
~~~

Không so báo cáo tháng 7 theo posting period 9.700.000 với báo cáo tháng làm việc sau hồi tố 9.850.000 rồi sửa mapping để ép hai số bằng nhau. Hai báo cáo có trục thời gian khác. Khoản nối 150.000 phải giải thích được qua OT-07, RET-07 và JL-RET-07.

Khi bàn giao báo cáo, ghi rõ trục thời gian ở tiêu đề hoặc tham số. Cột “tháng” không có định nghĩa sẽ làm người đọc nhầm tháng công với tháng ghi sổ.

HR-07 không cung cấp bảng lương thường kỳ tháng 8. Không tự thêm một bảng như vậy vào tổng. Nhánh TV-07 được thử trên bản sao riêng và không phát sinh lương mới trong ca.

### 12.4. Quyền xác nhận lịch sử khác với quyền sửa hồ sơ hiện tại

QL-A xác nhận công ngày 14/07 theo nhiệm vụ lịch sử. Điều đó không cấp lại quyền quản lý hồ sơ NV-07 hiện tại. Nhóm lương được đọc OT-07 đã duyệt để chạy hồi tố, không được sửa trực tiếp L-07 đã khóa hoặc tự duyệt tệp chi.

Mapping ngày gốc và authorization theo nhiệm vụ phải phối hợp. Giữ dữ liệu lịch sử đủ để tính đúng không có nghĩa mở toàn bộ quyền hiện tại cho người từng duyệt công.

Bằng chứng của ca cần giữ ngày công, người xác nhận, người duyệt bổ sung, trạng thái và reference. Nếu workflow không cho người có thẩm quyền xác nhận lịch sử, xử lý cấu hình hoặc đường phê duyệt đúng quy trình; không đưa nhân viên trở lại A để vượt kiểm soát.

## 13. Đối chiếu employee mapping đến khoản phải trả và tiền ra

### 13.1. Từ tạm ứng đến số lương còn phải trả

Số dư tạm ứng và lương phải trả đầu kỳ đều bằng 0. Ngày 10/07, ADV-07 ghi Nợ tạm ứng, Có tiền gửi 1.000.000. Đây là tiền ứng trước, không phải chi phí lương phát sinh thêm.

Ngày 31/07, L-07 tạo chi phí và lương phải trả 9.700.000. OFF-07 ghi Nợ lương phải trả, Có tạm ứng 1.000.000 để cấn khoản đã ứng:

~~~text
Tạm ứng sau OFF-07       = 1.000.000 − 1.000.000 = 0
Lương phải trả sau cấn   = 9.700.000 − 1.000.000 = 8.700.000
~~~

CHI-07 có **một dòng NV-07**, số tiền 8.700.000. Hai khoảng phân công và hai cost center không tự tạo hai người nhận lương. Cần có đường nối từ các dòng phân bổ chi phí đến khoản phải trả của cùng nhân viên theo thiết kế.

Thông tin tài khoản ngân hàng thật không được đưa vào bảng mapping học tập. Khi kiểm môi trường triển khai, dùng quyền và dữ liệu được phép, đồng thời giữ đúng employee identity xuyên suốt tạm ứng, cấn trừ và thanh toán.

### 13.2. ACK không thay bằng chứng thanh toán

BK-07 ngày 03/08 ghi Nợ lương phải trả, Có tiền gửi 8.700.000 theo dữ kiện. ACK hoặc biên nhận CHI-07 chỉ xác nhận một bước tiếp nhận tệp; không đủ để kết luận tiền đã chi hoặc công nợ đã tất toán.

Ngày 06/08, JL-RET-07 phát sinh thêm lương phải trả 150.000. Ngày 07/08, BK-RET-07 thanh toán 150.000. Sau bước này, cả tạm ứng và lương phải trả của phạm vi ca đều bằng 0.

| Mốc | Tạm ứng còn lại, VND | Lương phải trả còn lại, VND |
|---|---:|---:|
| Sau ADV-07 | 1.000.000 | 0 |
| Sau JL-07-A/B và OFF-07 | 0 | 8.700.000 |
| Sau BK-07 | 0 | 0 |
| Sau JL-RET-07 | 0 | 150.000 |
| Sau BK-RET-07 | 0 | 0 |

Một employee key đúng không tự chứng minh payment đã hoàn tất. Người đối chiếu cần reference và trạng thái nghiệp vụ tương ứng của từng bước.

### 13.3. Tổng kiểm soát và phân công trách nhiệm

~~~text
Hai tệp lương                    = 8.700.000 + 150.000
                                 = 8.850.000 VND

Tiền ra bao gồm tạm ứng           = 8.850.000 + 1.000.000
                                 = 9.850.000 VND

Chi phí cùng phạm vi sau hồi tố   = 9.700.000 + 150.000
                                 = 9.850.000 VND
~~~

Không cộng tạm ứng 1.000.000 thêm vào chi phí 9.850.000. Khoản tạm ứng đã được cấn với nghĩa vụ lương; nó giải thích lịch tiền ra, không tạo thêm thu nhập trong dữ kiện.

PAY-LAP không được duyệt bảng lương hoặc phát hành lệnh chi. PAY-DUYET kiểm tra, kế toán ghi sổ, thủ quỹ lập tệp và người được ủy quyền duyệt chi độc lập. Người sở hữu mapping không tự có quyền hoàn tất mọi bước vì nắm được các khóa liên hệ.

Mapping giúp truy đúng đối tượng. Các quyết định phê duyệt, ghi sổ và chi tiền vẫn cần actor, quyền và bằng chứng riêng.

## 14. Phân biệt mapping, authorization và báo cáo

### 14.1. Nhánh Fiori INC-07 là lỗi phạm vi quyền đã được xác định

HR-07 có nhánh riêng: sau điều chuyển, U-07 vẫn thấy ứng dụng nhưng thao tác B bị từ chối lúc **08:10 ngày 16/07**. INC-07 xác định vai trò mới thiếu phạm vi B.

Sau thay đổi được phê duyệt, thử lúc **09:00 bằng phiên mới**: thao tác B thành công và thao tác A vẫn bị từ chối. Giữ cả kết quả trước và sau. Không sửa employee cost center về A hoặc tạo thêm NV-07 để chữa lỗi authorization.

Việc thấy tile hoặc đăng nhập thành công không chứng minh backend cho phép giao dịch B. Ngược lại, CC-B đã tồn tại và assignment đúng không tự cấp quyền B. Kết luận mapping đạt và kết luận authorization đạt phải dựa trên những bằng chứng riêng.

| Kiểm tra | Kết quả được phép kết luận |
|---|---|
| Đọc master và assignment thấy CC-B đúng từ 16/07 | Dữ liệu phân công được kiểm là đúng |
| U-07 thấy tile ứng dụng | Người dùng thấy điểm vào ứng dụng |
| U-07 bị từ chối thao tác B lúc 08:10 | Kiểm tra giao dịch B chưa đạt |
| Phiên mới lúc 09:00 cho phép B và từ chối A | Hai phép kiểm phạm vi sau sửa đã đạt |
| Chỉ có thông báo “role updated” | Chưa đủ bằng chứng giao dịch theo phạm vi |

Tên incident INC-07 là reference của ca, không phải mã thông báo chuẩn cho mọi hệ thống SAP. Khi kiểm triển khai thật, lưu thông báo lỗi và ứng dụng thực tế, phạm vi B còn thiếu, thay đổi được duyệt và kết quả thử lại.

### 14.2. Kiểm quyền theo người dùng, ngày và thao tác

Ngày 15/07, U-07 được nhập yêu cầu thuộc A; bị từ chối ở B, không tự duyệt và không xem lương người khác. Từ ngày 16/07, U-07 được nhập thuộc B, QL-B duyệt công B; U-07 không được ghi A và QL-A không được sửa hồ sơ NV-07 hiện tại.

Ngày 06/08, nhóm lương được đọc OT-07 đã duyệt để xử lý hồi tố. Không được sửa L-07 đã khóa hoặc tự duyệt tệp chi. Kiểm này phải dùng đúng người dùng và thao tác nghiệp vụ; ảnh chụp vai trò không thay kết quả chạy ứng dụng.

| Ngày hoặc nhánh | Phép kiểm cho phép | Phép kiểm từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu A | Nhập B, tự duyệt, xem lương người khác |
| Từ 16/07 | U-07 nhập B; QL-B duyệt công B | U-07 nhập A; QL-A sửa hồ sơ hiện tại |
| Hồi tố 06/08 | Đọc OT-07 đã duyệt theo nhiệm vụ | Sửa L-07 đã khóa, tự duyệt chi |
| TV-07 từ 01/09, bản sao riêng | Người có quyền lưu trữ tra lịch sử | U-07 đăng nhập hoặc giao dịch |

Nếu vai trò A cũ còn kế thừa trên bản sao kiểm thử, cần tái hiện lỗi, xác định đúng nguồn cấp quyền, thu hồi tại nguồn đó và thử lại bằng phiên mới. Không chỉ xóa một dòng hiển thị rồi bỏ qua role tổng hợp, nhóm hoặc cơ chế cấp quyền đã tạo nó.

Bằng chứng cần giữ actor, thời gian, ứng dụng, reference, thao tác và kết quả. Quyền đọc profile HR không tự chứng minh quyền ghi trong ứng dụng nghiệp vụ khác. Cũng không suy từ một lần từ chối rằng mọi đường truy cập đã được kiểm.

Bảng identity mapping có thể ghi liên hệ U-07 với user kỹ thuật đích để hỗ trợ truy quyền. Không lưu mật khẩu, token hoặc bí mật đăng nhập trong bảng. Identity mapping không thay role assignment và phạm vi authorization.

### 14.3. Headcount kiểm số người, không đếm dòng lịch sử

HR-07 có 9 người nền ở A và 7 người nền ở B không thay đổi. Các người nền chỉ tham gia kiểm số người, không nằm trong bảng lương thực hành.

| Ngày chốt | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 có hiệu lực, nhánh riêng | 9 | 7 | 16 |

Hai bản ghi NV-07/A và NV-07/B không làm tổng thành 18. Dataset lịch sử toàn kỳ có thể chứa cả A và B để mô tả sự dịch chuyển, nhưng headcount tại một ngày phải chọn phân công đúng ngày và đếm theo định nghĩa người của báo cáo.

Tổng 17 cũng chưa tự chứng minh identity mapping đúng. Một người nền bị thiếu và NV-07 bị nhân đôi có thể bù trừ về số lượng. Khi kiểm thành phần, dùng danh sách định danh thử nghiệm hoặc đường truy vết được cấp quyền để xác minh ai đã được đếm.

Cần ghi rõ thời điểm chốt. Báo cáo ngày 15/07 và báo cáo ngày 16/07 đều có tổng 17 nhưng phân bố A/B khác nhau. Kiểm chỉ tổng chung sẽ bỏ sót điều chuyển sai ngày.

### 14.4. Quyền BI giữ đúng phạm vi và mức chi tiết

BI-A chỉ thấy số người tổng hợp của A; BI-AB thấy A và B; BI-0 không thấy dữ liệu. Cả ba không được xem lương cá nhân qua chi tiết hoặc export. Thực hiện bằng tài khoản đúng vai trò, bao gồm kiểm đường xuất dữ liệu nếu được cung cấp trong ứng dụng.

Một lookup mapping hoạt động không phải căn cứ để mở export toàn bộ employee/payroll cho BI. Báo cáo mẫu có count đúng nhưng cho xuất lương cá nhân vẫn không đạt yêu cầu quyền của ca.

Với dữ liệu tài chính, cần giữ riêng ngày làm việc, kỳ ghi sổ và identity. Không join hai dòng assignment của NV-07 với toàn bộ L-07 theo mỗi employee ID rồi nhân chi phí thành 19.400.000. Khi giao dịch có ngày và reference xác định, phép nối phải chọn đúng khoảng có hiệu lực hoặc dùng bảng nối đã thiết kế.

Ví dụ, OT-07 chỉ nối đến phân công A theo ngày 14/07. Nó không được nối đồng thời đến A và B chỉ vì cả hai thuộc NV-07. Tương tự, một dòng thanh toán cho người nhận không tự chia thành hai người nhận khi nối với lịch sử phân công.

### 14.5. Nhánh TV-07 giữ lịch sử nhưng chặn truy cập hiện tại

TV-07 có hiệu lực **00:00 ngày 01/09**. Thử trên bản sao riêng, không tính thêm lương. Từ mốc này, U-07 không được đăng nhập hoặc giao dịch; người có quyền lưu trữ chỉ được tra lịch sử trong phạm vi được cấp.

Giữ danh tính, key mapping và lịch sử hai khoảng đã có. Không xóa NV-07 khỏi bảng mapping để thay cho cơ chế chặn tài khoản. Xóa mapping có thể phá truy nguyên công và chứng từ mà không bảo đảm các phiên hoặc tài khoản đích đã bị chặn.

Cần kiểm cơ chế identity và authorization của từng ứng dụng nằm trong phạm vi. Một hệ thống nguồn ghi trạng thái nghỉ việc không tự chứng minh mọi đích đã nhận và thực thi trạng thái đó.

Nhánh TV-07 có mục tiêu kiểm quyền và headcount sau mốc hiệu lực. Không đưa người nền vào payroll và không tạo bảng lương mới để làm phép kiểm này.

## 15. Theo dõi từ message đến kết quả nghiệp vụ

### 15.1. Ghi riêng các mức trạng thái

| Mức | Bằng chứng có thể cung cấp | Chưa đủ để kết luận |
|---|---|---|
| Đọc hoặc trích xuất nguồn | Payload hoặc record đã được lấy | Mapping đúng và đích đã ghi |
| Middleware nhận hoặc xử lý | Flow đã nhận, chuyển hoặc xử lý kỹ thuật theo log | Assignment đã đúng trong ứng dụng |
| Đích nhận hoặc staging | Request đã tới nơi tiếp nhận | Master reference và validation đã đạt |
| Application update | Record đã ghi hoặc bị từ chối với lỗi cụ thể | Payroll, journal và payment đã hoàn tất |
| Readback nghiệp vụ | Identity, phạm vi và timeline đã kiểm khớp | Mọi hệ thống sau đó cũng đã hoàn tất |
| Payroll, kế toán, thanh toán | Bước nghiệp vụ tương ứng có reference và kết quả | Có thể suy tất cả từ một ACK trước đó |

Một message màu xanh ở middleware có thể đi cùng lỗi tại application target. Data Replication Monitor cần được hiểu theo cơ chế confirmation và cấu hình của đường tích hợp. Không lấy tên trạng thái làm bằng chứng thay việc đọc lại hai khoảng phân công.

Nếu chỉ nhận được ACK, kết luận phù hợp là đã có ACK ở bước được xác định. Không nâng kết luận thành “đã đồng bộ đúng cost center”, “đã chốt lương” hoặc “đã trả tiền” khi chưa có bằng chứng tương ứng.

### 15.2. Chọn công cụ theo đường tích hợp thực tế

SAP mô tả các công cụ theo dõi EC–S/4HANA như Data Replication Monitor phía Employee Central, middleware monitoring, web service message monitoring, application logs và request viewers phía S/4HANA. Khả năng sử dụng phụ thuộc interface và release. [SAP – Monitoring Tools for Data Replication from Employee Central](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EC_S4_HCM_INTEGRATION/ff6b495d894a4685accf7e4bfa75da1b/a754f7ac3ef84264b1cf89a0dfe4ef01.html).

Trong kịch bản có hỗ trợ, nhóm triển khai có thể dùng SRT_MONI, SLG1 hoặc request viewer tương ứng. Với Cloud, MDI hoặc API khác, dùng monitor và log được phát hành cho đường tích hợp đó. Không yêu cầu mọi tenant có transaction của môi trường on-premise.

Người Functional cần đưa được business key, field và khoảng ngày lỗi để nhóm tích hợp tìm đúng request. Không phải mọi người đều cần đọc toàn bộ payload nhạy cảm. Chỉ trích các trường và log đủ giải thích, theo quyền được cấp.

### 15.3. Mẫu nhật ký MAP-07

| Trường nhật ký | Nội dung cần giữ |
|---|---|
| Business reference | DC-07 |
| Person reference | NV-07 |
| Source assignment | NV-07/B |
| Hiệu lực nghiệp vụ | 16/07/2026 đến hết 31/08/2026 |
| Source cost center label | CC-B |
| Source field kỹ thuật | Tên field thật được cấu hình |
| Target key đã resolve | Giá trị thật từ mapping được duyệt |
| Target context | System/client, company code và controlling area thật |
| Failure stage | Validation master/reference ở đích |
| Business exception | MAP-07 |
| Trạng thái sẵn sàng chốt | NV-07 bị chặn |
| Sửa phụ thuộc và gửi bù | References tương ứng |
| Readback | Một employee, hai khoảng đúng |
| Điều kiện bỏ chặn | HR và kế toán ký xác nhận |
| Attempt tracking | Message ID, run ID hoặc correlation của lần xử lý |

Các ô yêu cầu “giá trị thật” là hướng dẫn điền biểu mẫu, không phải chuỗi để gửi nguyên vào API. Không lấy NS01 tự điền vào controlling area hoặc dùng U-07 thay PERNR khi chưa có xác nhận.

Một nhật ký tốt cho biết lỗi ở dữ liệu, mapping, master đích, application update hay quyền. Dòng “sync failed” không đủ để quyết định ai phải sửa và sau đó cần thử lại bước nào.

### 15.4. Ghi phiên bản cấu hình thực sự được dùng

Giữ rule hoặc mapping version, thời điểm triển khai, interface và lần chạy có liên quan. Nếu employee, organization và time đi qua nhiều luồng, xác định luồng nào dùng quy ước khóa nào và nơi nào phải thống nhất.

Một bảng thiết kế đã ký không chứng minh runtime đang dùng bản đó. Nếu log cho thấy phiên bản cũ, cần giải quyết việc triển khai hoặc chọn đúng endpoint trước khi sửa lại dữ liệu nguồn.

Lỗi có thể chỉ ở luồng time trong khi employee organizational assignment vẫn đúng. Không đổi khóa trên toàn hệ thống nếu bằng chứng cho thấy một interface đang đọc nhầm field. Xác định phạm vi sửa và dữ liệu bị ảnh hưởng từ nguyên nhân cụ thể.

## 16. Quy trình lập và triển khai bảng ánh xạ

### Bước 1 — Xác định đối tượng và nơi sử dụng

Liệt kê source/target entities, fields, keys, namespaces, company/controlling context và các bên tiêu thụ. Xác định record dùng cho nhân sự, quyền, payroll, posting hay analytics để biết yêu cầu lịch sử và số lượng quan hệ.

Với HR-07, mục tiêu là giữ một NV-07, hai khoảng phân công liên tục, đúng cost center theo ngày và truy được L-07/RET-07. Những mã kỹ thuật chưa được cung cấp phải nằm trong danh sách cần xác nhận.

Phân biệt bảng thiết kế logic với cấu hình sẵn sàng chạy. Một template có nhãn CC-A/CC-B giúp thảo luận, nhưng không được đưa vào runtime như thể đó chắc chắn là key thật.

### Bước 2 — Chốt nguồn chuẩn và người chịu trách nhiệm

HR xác nhận danh tính, employment, TD-07/DC-07 và timeline tổ chức. Kế toán/CO xác nhận company code, cost centers, controlling context và hiệu lực master. Nhóm tích hợp xác nhận entities, keys, quy tắc chuyển đổi và runtime.

Nếu một trường có hai bên cùng sửa, cần chốt nguồn có thẩm quyền, quy tắc ưu tiên và đường điều chỉnh. Không thiết lập cập nhật vòng giữa hai hệ thống khi chưa biết bên nào được quyết định giá trị cuối.

Sự có mặt của field ở một hệ thống không tự làm hệ thống đó thành nguồn chuẩn. Đặc biệt, cost center có thể được quản trị tại S/4HANA và sao chép sang HR theo kiến trúc đã chọn.

### Bước 3 — Điền technical keys và kiểm master

Lấy IDs từ nguồn được phép, giữ namespace, chữ hoa/thường theo yêu cầu và số 0 đầu. Đọc đúng record đích trong system/client, context và ngày cần xử lý.

Với NV-07, cần biết chính xác person/employment/workforce hoặc personnel identifiers của kịch bản. Với cost center, cần khóa và controlling/company context đã được xác nhận. Không đánh dấu sẵn sàng khi mới có description.

Nếu CC-B chưa đủ điều kiện ở đích, giữ MAP-07 và chặn hồ sơ theo ca. Không dùng một record cùng tên ở client khác hoặc controlling area khác để điền cho xong.

### Bước 4 — Định nghĩa chuyển đổi và hiệu lực

Viết quy tắc direct mapping, lookup, định dạng khóa, missing values, ambiguous values và khoảng ngày. Ghi rõ mỗi rule đọc field nào và tạo field nào.

Kiểm những điểm biên 15/07 và 16/07, đồng thời kiểm khoảng trước/sau để phát hiện gap hoặc overlap. Nếu dùng external ID cho cost center, từng interface phải đọc đúng field được quy định.

Kết quả lỗi phải rõ. Một giá trị không resolve được cần bị chặn hoặc chuyển ngoại lệ theo thiết kế, không tự rơi về cost center cũ. Nếu có cost distribution hợp lệ trong một kịch bản khác, bảng một cost center không được thay cho tỷ lệ đã duyệt.

### Bước 5 — Triển khai bằng cơ chế được hỗ trợ

Sử dụng công cụ key/value mapping, customizing hoặc integration content đã chọn cho giải pháp. Ghi change reference, phiên bản, người thực hiện và phê duyệt theo quy trình môi trường.

Không cập nhật trực tiếp database keys hoặc bảng mapping để vượt lỗi. Cần phân biệt thao tác đọc kỹ thuật phục vụ điều tra với thao tác sửa bằng đường không được hỗ trợ.

Sau triển khai, chứng minh lần xử lý đang dùng phiên bản mới. Đối chiếu thiết kế, cấu hình runtime và giá trị resolve thực tế.

### Bước 6 — Đảm bảo phụ thuộc và xử lý gửi bù

Chuẩn bị company/controlling context, cost center và các organization masters mà bước tiêu thụ cần. Nếu employee event đến trước master, giữ lại để xử lý lại theo giải pháp được duyệt.

Trong MAP-07, đồng bộ CC-B từ nguồn có thẩm quyền, gửi bù DC-07 và đọc application result. Đọc lại hai khoảng phân công; chỉ bỏ chặn sau chữ ký HR và kế toán.

Không dùng lần gửi bù để tạo người mới. Business reference, identity mapping và trạng thái xử lý phải cho thấy đây là cùng quyết định điều chuyển được xử lý lại.

### Bước 7 — Readback lịch sử và kiểm replay

Đọc identity, organization, company và cost center ở đúng ngày. Phát lại TD-07/DC-07 cùng mã và nội dung; xác minh một employee và timeline không bị nhân bản hoặc thay đổi sai.

Với giao dịch, kiểm replay OT-07 và thông báo BK-RET-07 không sinh thêm bảng lương, chi phí, khoản phải trả hay tiền ra. Một bảng nhận message không trùng chưa đủ bảo vệ các bước sau.

Khi timeout, kiểm trạng thái theo business reference trước khi retry. Không đổi employee ID hoặc event key để ép hệ thống tạo mới khi kết quả lần trước chưa rõ.

### Bước 8 — Đối chiếu nghiệp vụ và bàn giao

Truy TS-A/TS-B đến L-07 rồi JL-07-A/B. Truy OT-07 đến RET-07 rồi JL-RET-07, giữ CC-A theo ngày 14/07. Kiểm company scope, số giờ, số tiền, tạm ứng, phải trả và tiền ra theo phạm vi ca.

Chạy headcount tại ngày và các phép kiểm quyền được giao bằng đúng actor. Kết luận từng lớp theo bằng chứng đã có. Nếu chưa thử payment hoặc BI, ghi rõ phần đó chưa được xác minh, không suy từ mapping.

Bàn giao phải đủ để người nhận hiểu khóa nào là thật, dữ kiện nào là nhãn logic, rule nào đang chạy và ngoại lệ nào còn chặn.

## 17. Ma trận kiểm tra mapping

| Case | Đầu vào hoặc điều kiện | Kết quả phải đạt |
|---|---|---|
| Định danh tuyển dụng | TD-07, NV-07, U-07 | Một employee; các loại khóa có liên hệ được xác nhận |
| Replay tuyển dụng | TD-07 cùng mã và nội dung | Không thêm employee |
| Điều chuyển tương lai | DC-07 duyệt 13/07, hiệu lực 16/07 | Không đưa B bắt đầu từ 13/07 |
| Biên A/B | Ngày 15/07 và 16/07 | A kết thúc hết 15/07; B bắt đầu 16/07 |
| Company scope | A và B cùng NS01 | Không tạo company transfer trái dữ kiện |
| Thiếu master | Đích chưa có CC-B | MAP-07; chặn NV-07; không fallback CC-A |
| Gửi bù | CC-B đã hợp lệ, DC-07 được xử lý lại | Hai khoảng đúng; HR và kế toán xác nhận trước bỏ chặn |
| Replay điều chuyển | DC-07 cùng mã và nội dung | Cùng một người và timeline đúng |
| Chi phí ban đầu | TS-A/TS-B đã duyệt | CC-A 4.400.000; CC-B 5.300.000 |
| Ngày hồi tố | OT-07 ngày công 14/07, xử lý 06/08 | 150.000 về CC-A, ghi sổ tháng 8 |
| Replay hồi tố | OT-07 được gửi lại | Không thêm chi phí hoặc khoản chi |
| Danh tính thanh toán | Hai assignment, CHI-07 | Một dòng NV-07, 8.700.000 sau cấn |
| Mức chi tiết báo cáo | Lịch sử A/B và headcount tại ngày | Tổng 17 trước TV-07, không đếm thành 18 |
| Authorization | Nhánh Fiori INC-07 | 08:10 B bị từ chối; 09:00 B được phép và A bị từ chối |
| Nghỉ việc | Bản sao TV-07 từ 01/09 | Giữ lịch sử, chặn U-07, không thêm lương |

Mỗi dòng cần actor, kênh, reference, thời gian và kết quả đọc lại thực tế. Một cột PASS chung không thay bằng chứng.

Ngoài các ca dương tính, cần phép kiểm giá trị không xác định và khóa mơ hồ trong phạm vi cấu hình thực tế. Kết quả mong đợi là hệ thống đưa ra ngoại lệ có thể xử lý, không lựa chọn record đầu tiên hoặc bỏ trống cost center một cách im lặng.

Phép kiểm biên phải phù hợp cách lưu ngày của hệ thống. Nếu nơi này dùng ngày kết thúc bao gồm cả ngày và nơi kia dùng mốc kết thúc loại trừ, bảng mapping phải mô tả chuyển đổi đó. Không chỉ so hai chuỗi ngày mà bỏ qua ý nghĩa khoảng.

## 18. Những sai lệch dễ chẩn đoán nhầm

| Triệu chứng | Kiểm đầu tiên | Cách sửa không có căn cứ |
|---|---|---|
| Cùng tên nhưng có hai employee IDs | Namespace, person/employment key và key mapping | Gộp người chỉ theo tên |
| U-07 đăng nhập được nhưng không resolve employee | Liên hệ login với business identity | Dùng username làm PERNR mặc định |
| Department B đúng, expense vẫn CC-A | Nguồn account assignment, ngày công và posting inputs | Đổi tên department |
| Company code đổi khi A chuyển B | Mapping organization bị trộn với company | Chấp nhận vì tổng chi phí khớp |
| CC-B có nhưng đích vẫn báo không tìm thấy | System/client, context, key field và validity | Tạo thêm master trùng |
| Khóa cost center được resolve khác dự kiến | Explicit mapping, quy tắc định dạng và external ID | Tự cắt chuỗi ngoài rule đã chọn |
| Current record đúng nhưng chi phí tháng 7 sai | Lịch sử, ngày công, future/correction records | Gán cost center hiện tại cho toàn kỳ |
| OT-07 đi về CC-B | Ngày dùng để resolve assignment | Thay ngày công gốc thành ngày xử lý |
| Báo cáo nhân đôi expense | Quan hệ join employee với nhiều dòng lịch sử | Xóa một assignment đúng |
| Middleware xanh nhưng đích không đổi | Application log, staging, confirmation và readback | Bỏ chặn theo ACK |
| Dữ liệu đúng nhưng giao dịch B bị từ chối | Quyền tại ứng dụng/backend, INC-07 | Đổi mapping về A |
| Thông báo ngân hàng phát lại gây trả trùng | Business reference và trạng thái payment | Đổi employee ID để chạy tiếp |

Một trình tự điều tra hữu ích là xác định người và nghiệp vụ, chọn đúng thời điểm, kiểm khóa đầy đủ context, kiểm application outcome rồi truy bước nghiệp vụ kế tiếp. Trình tự này giúp tránh sửa cấu hình ở một lớp trong khi nguyên nhân nằm ở lớp khác.

Ví dụ, “CC-B có trong màn hình” còn thiếu thông tin hệ thống, client, controlling area và ngày. “Nhân viên ở B” còn thiếu câu hỏi ngày nào và nguồn account assignment nào. “Flow thành công” còn thiếu câu hỏi thành công ở bước nào.

Khi tìm được nguyên nhân, xác định phạm vi dữ liệu bị ảnh hưởng. Một rule mới có thể cần reprocess những event cụ thể, còn chứng từ đã ghi sổ cần quy trình điều chỉnh riêng. Không coi việc sửa một dòng mapping là bằng chứng mọi dữ liệu cũ đã đúng.

## 19. Hồ sơ ánh xạ đủ để bàn giao

Một bộ hồ sơ cần cho người nhận truy được từ yêu cầu đến runtime và kết quả nghiệp vụ:

- Phạm vi hệ thống, release, tenant/client, interface và nguồn chuẩn.
- Data dictionary về entities, keys, kiểu dữ liệu, namespace và số lượng quan hệ.
- Identity mapping cùng các technical IDs đã xác minh.
- Mapping organization, company code và cost center có context, validity, chuyển đổi và cách xử lý lỗi.
- Timeline phân công, quyết định nguồn và phiên bản mapping đã dùng.
- Runtime configuration, change reference và người phê duyệt.
- Logs của luồng chuẩn, thiếu master, gửi bù và replay.
- Readback tại đúng ngày, cùng các tổng kiểm soát về người, giờ và tiền.
- Trace từ TS-A, TS-B và OT-07 đến các chứng từ liên quan.
- Những phần quyền, payroll, ngân hàng, BI hoặc ứng dụng chưa có bằng chứng.

Một kết luận triển khai chỉ được dùng khi đã có bằng chứng thật tương ứng. Ví dụ cách trình bày:

> Đã xác minh một NV-07 và hai khoảng phân công: A/CC-A từ 01/07 đến hết 15/07, B/CC-B từ 16/07 đến hết 31/08. MAP-07 giữ chặn đến khi CC-B được đồng bộ, DC-07 gửi bù và HR cùng kế toán xác nhận. L-07 phân chi phí 4.400.000/5.300.000; RET-07 chỉ ghi phần chênh 150.000 về CC-A theo ngày 14/07. Các phép replay đã kiểm không thêm nhân viên hoặc chi phí và khoản chi. Technical identifiers, phiên bản mapping và readback nằm trong hồ sơ môi trường thử.

Đoạn trên là mẫu kết luận theo kết quả mong đợi của bài học, không phải thông báo một môi trường SAP thực tế đã được kiểm trong lúc đọc bài.

Nếu chưa được cung cấp technical keys, gọi bộ bảng là mapping logic hoặc template và ghi rõ điểm cần xác nhận. Trong triển khai thật, chưa có target keys và readback thì chưa đủ căn cứ kết luận sẵn sàng vận hành.

Không nhầm bàn giao mapping với bàn giao toàn bộ quy trình nhân sự–lương. Người nhận phải biết lớp nào đã được kiểm, lớp nào phụ thuộc nhóm khác và ngoại lệ nào còn mở.

## 20. Bài tập thực hành

Các bài dùng HR-07 ở phần liên quan. Bài 2 có ví dụ khóa riêng để kiểm logic, không thay dữ kiện của HR-07. Tự giải trước khi xem mục 21.

### Bài 1 — Phân biệt đối tượng và khóa

Đánh dấu đúng hoặc sai, kèm một câu giải thích:

1. NV-07/A và NV-07/B phải được tạo thành hai employee IDs.
2. U-07 là login được giao nên tự động là PERNR hoặc BP đích.
3. A và B cùng NS01 nghĩa điều chuyển này không tự trở thành chuyển company code.
4. Department luôn ánh xạ một-một với cost center trong mọi hệ thống.
5. Mapping cost center cần context và ngày hiệu lực, không chỉ description.
6. Replay có message ID mới luôn là business event mới.
7. Sửa mapping không tự sửa mọi journal đã ghi sổ.
8. Master mapping đúng chưa chứng minh authorization của ứng dụng đúng.

### Bài 2 — Khóa thiếu phạm vi

Ví dụ độc lập: hai cost centers cùng có local key **0000007100**, nhưng thuộc controlling areas C001 và C002. Nhãn nguồn HR-CC-X chưa có company/controlling context hoặc mapping được duyệt. Một người chọn record đầu tiên ở C001.

Vì sao kết quả đó không đủ căn cứ? Cần bổ sung các dữ kiện và cột nào? Nếu dùng định dạng ghép khóa, có được tự ghép NS01 với 0000007100 vì NS01 là company label đã biết không?

### Bài 3 — Hiệu lực điều chuyển

DC-07 được duyệt ngày 13/07 nhưng có hiệu lực 00:00 ngày 16/07. Một extract gán B từ 13/07; extract khác giữ A đến hết 16/07 trong khi B cũng bắt đầu 16/07.

Chỉ ra lỗi của từng extract và viết timeline đúng. Vì sao chỉ mở current record ngày 31/07 không đủ nghiệm thu?

### Bài 4 — MAP-07 và gửi bù

Hệ thống đích chưa có CC-B khi nhận DC-07. Nhóm tích hợp đề xuất gán NV-07 về CC-A cho toàn tháng để chốt lương đúng hạn.

Đánh giá đề xuất, liệt kê chuỗi xử lý đúng, điều kiện bỏ chặn và phép kiểm replay TD-07/DC-07. ACK của middleware có đủ để bỏ chặn không?

### Bài 5 — Đối chiếu công và chi phí

Dùng TS-A/TS-B của HR-07. Tính tổng giờ thường, giờ theo lịch, phép còn, chi phí CC-A/CC-B và L-07.

Vì sao không chia 9.700.000 theo tỷ lệ 15/31 và 16/31? CHI-07 có cần hai dòng người nhận vì có hai cost centers không? Số tiền CHI-07 sau cấn tạm ứng là bao nhiêu?

### Bài 6 — Hồi tố và hai trục thời gian

OT-07 gồm 2 giờ ngày 14/07, được HR duyệt ngày 06/08. Một phương án resolve cost center theo ngày 06/08 và đưa 150.000 sang CC-B.

Hãy bác phương án đó và ghi resolution đúng. Tính CC-A/CC-B sau hồi tố, tổng chi phí và bảng theo kỳ ghi sổ. Có được sửa L-07 đã khóa không?

### Bài 7 — Replay, tạm ứng và thanh toán

Dùng số liệu HR-07, tính tạm ứng và phải trả sau OFF-07, tổng hai tệp lương và tiền ra bao gồm tạm ứng. ACK của CHI-07 có đủ tất toán không?

Nếu OT-07 hoặc thông báo BK-RET-07 được phát lại, điều gì phải giữ nguyên? Vì sao cần phân biệt business reference với message ID?

### Bài 8 — Mapping, quyền và đếm người

Tính số người A/B tại 15/07, 16/07, 31/07 và sau TV-07. Nếu employee history có hai assignment rows cho NV-07, có được báo tổng 18 người không?

INC-07 cho kết quả B bị từ chối lúc 08:10, sau đó B được phép và A bị từ chối lúc 09:00. Có được chữa bằng đổi mapping CC-B thành CC-A không? BI-A, BI-AB và BI-0 có được xem lương cá nhân để kiểm số người không?

## 21. Đáp án và cách giải thích

### Bài 1 — Đáp án

| Câu | Kết luận | Giải thích |
|---|---|---|
| 1 | Sai | NV-07 là một người với hai bản ghi phân công theo thời gian. NV-07/A và NV-07/B không tự là hai employee IDs hoặc hai employments. |
| 2 | Sai | U-07 là login. PERNR, BP, person và employment IDs thuộc các loại định danh khác; phải xác minh liên hệ trong kịch bản thực tế. |
| 3 | Đúng | Hai đơn vị cùng NS01 không tạo căn cứ tự động chuyển company code. Company code kỹ thuật tương ứng NS01 vẫn phải được xác nhận. |
| 4 | Sai | Quan hệ tổ chức và cost center phụ thuộc thiết kế, hiệu lực và nguồn account assignment. Không có quy tắc một-một áp dụng cho mọi hệ thống. |
| 5 | Đúng | Local key hoặc tên riêng lẻ có thể mơ hồ. Cần system/client, context, field nguồn, target key và hiệu lực thích hợp. |
| 6 | Sai | Message ID phân biệt lần vận chuyển. Replay cùng business reference và nội dung vẫn có thể là cùng một nghiệp vụ. |
| 7 | Đúng | Runtime mapping mới không tự thay nội dung chứng từ đã ghi sổ. Cần xử lý dữ liệu bị ảnh hưởng theo quy trình thích hợp. |
| 8 | Đúng | Master và assignment đúng là bằng chứng dữ liệu. Quyền ứng dụng phải được kiểm bằng actor và thao tác tương ứng. |

Điểm cần giữ là không dùng một loại khóa thay cho mọi loại khóa. Tên hiển thị, login, định danh người, personnel number, employment và BP có thể liên quan nhưng không đồng nghĩa.

### Bài 2 — Đáp án

Chọn record đầu tiên ở C001 là không đủ căn cứ vì dữ liệu nguồn chưa xác định controlling area hoặc một mapping đã được duyệt. Hai đối tượng cùng local key vẫn có thể là hai cost centers khác nhau khi context khác.

Bảng cần bổ sung ít nhất:

| Nhóm thông tin | Nội dung cần làm rõ |
|---|---|
| Nguồn | Hệ thống, tenant/client khi có, entity và field chứa HR-CC-X |
| Phạm vi khóa nguồn | Namespace, key nguồn và ý nghĩa của key |
| Đích | Hệ thống, client, entity và local key 0000007100 |
| Context đích | Controlling area phù hợp; company context theo master và interface |
| Hiệu lực | Khoảng ngày mapping và master hợp lệ |
| Quy tắc | Lookup hoặc chuyển đổi được chọn cho kịch bản |
| Phê duyệt | Chủ sở hữu HR, kế toán/CO và reference xác nhận |
| Ngoại lệ | Cách chặn hoặc xử lý khi thiếu/mơ hồ, không tự chọn record đầu |

Không được tự ghép NS01 với 0000007100. NS01 là nhãn công ty của HR-07, không phải controlling area đã xác nhận của ví dụ độc lập. Kể cả khi chuỗi ghép có đúng độ dài, ý nghĩa khóa vẫn có thể sai.

Nếu interface sử dụng định dạng ghép controlling area và cost center, phải biết đúng controlling area, đúng field nguồn và rule được áp dụng. Nếu explicit mapping có vai trò trong logic xác định khóa của kịch bản, cần kiểm mapping thực tế; không chỉ suy từ hình thức chuỗi.

Khi chưa đủ dữ liệu, kết quả phù hợp là ghi ngoại lệ và xin xác nhận đúng đối tượng qua người có thẩm quyền. Không ghi một target tùy ý để làm bài kiểm kỹ thuật chuyển sang xanh.

### Bài 3 — Đáp án

Extract đưa B bắt đầu 13/07 đã nhầm ngày phê duyệt với ngày hiệu lực. DC-07 được duyệt sớm để chuẩn bị; phân công B chỉ có hiệu lực 00:00 ngày 16/07.

Extract giữ A đến hết 16/07 trong khi B bắt đầu 16/07 tạo overlap trong ngày 16/07. Một truy vấn ngày đó có thể trả hai phân công, làm sai quyền, headcount hoặc phân bổ chi phí.

Timeline đúng theo ngày bao gồm:

| Bản ghi | Bắt đầu | Kết thúc bao gồm | Đơn vị | Cost center | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Nếu dùng khoảng nửa mở để so sánh thời điểm:

~~~text
A = [01/07/2026 00:00, 16/07/2026 00:00)
B = [16/07/2026 00:00, 01/09/2026 00:00)
~~~

Hai cách biểu diễn có cùng ý nghĩa khi chuyển đổi đúng. Không áp dụng công thức ngày kết thúc một cách máy móc nếu API hoặc ứng dụng dùng quy ước khác.

Current record ngày 31/07 chỉ cho thấy trạng thái tại ngày đó. Cả timeline đúng lẫn timeline B bắt đầu sai từ 13/07 đều có thể cho current record B. Phải đọc lịch sử và kiểm biên để phát hiện lỗi.

Ngoài timeline, cần xác nhận vẫn một employee, company scope không bị đổi trái dữ kiện và CC-B tồn tại hợp lệ cho khoảng B. Một current record đúng không bù cho những lỗi này.

### Bài 4 — Đáp án

Đề xuất CC-A toàn tháng phải bị bác. Nó che việc thiếu CC-B và làm sai 5.300.000 chi phí phần B trong L-07, dù tổng 9.700.000 vẫn có thể khớp.

Chuỗi xử lý đúng:

1. Ghi ngoại lệ MAP-07, gắn với NV-07 và DC-07.
2. Chặn chốt lương cho hồ sơ NV-07 theo ca.
3. Xác định technical key và context CC-B mà hệ thống đích đang thiếu.
4. Đồng bộ CC-B từ nguồn có thẩm quyền và xác minh hiệu lực tại đích.
5. Kiểm mapping nguồn–đích, sau đó gửi bù DC-07.
6. Đọc application outcome và đọc lại timeline A/B.
7. Xác nhận một người, hai khoảng đúng, không gap hoặc overlap.
8. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.

ACK middleware không đủ bỏ chặn. Nó không thay application result, readback và chữ ký bắt buộc. Master sync thành công cũng chưa đủ nếu employee event chưa được xử lý lại đúng.

Replay TD-07 hoặc DC-07 cùng mã và nội dung phải giữ một employee. Sau replay điều chuyển, vẫn chỉ có hai khoảng nghiệp vụ đúng theo ca, không phát sinh người hoặc phân công trùng do đổi message ID.

Không được tạo NV-07 mới, đổi company code để ép nhận CC-B hoặc dùng quyền admin bỏ qua điều kiện xác nhận. Các cách đó không giải quyết đúng dependency thiếu master.

### Bài 5 — Đáp án

~~~text
Giờ thường = 80 + 96 = 176 giờ
Giờ phép có lương = 8 giờ
Giờ theo lịch = 176 + 8 = 184 giờ
Giờ làm thêm ban đầu = 4 giờ ngoài lịch
Phép còn = 16 − 8 = 8 giờ

CC-A = (80 + 8) × 50.000
     = 4.400.000 VND

CC-B = 96 × 50.000 + 4 × 75.000 + 200.000
     = 5.300.000 VND

L-07 = 4.400.000 + 5.300.000
     = 9.700.000 VND
~~~

Không chia theo 15/31 và 16/31 vì dữ kiện đã cho giờ và khoản đã duyệt theo từng phần. Phép ngày 09/07 thuộc A, làm thêm ngày 21/07 thuộc B và khoản phụ cấp 200.000 được giao cho B. Một phép chia ngày lịch không bảo toàn các căn cứ đó.

Phải kiểm cả 4.400.000 của CC-A và 5.300.000 của CC-B. Chỉ thấy tổng L-07 bằng 9.700.000 chưa đủ kết luận mapping đúng.

CHI-07 có một dòng NV-07, không phải hai người nhận. Số tiền sau cấn ADV-07 là:

~~~text
9.700.000 − 1.000.000 = 8.700.000 VND
~~~

Hai dòng chi phí trong chứng từ và hai assignment intervals mô tả việc phân bổ, không làm thay đổi số người nhận lương. Thiết kế dữ liệu phải nối được các mức chi tiết này mà không nhân đôi nghĩa vụ.

### Bài 6 — Đáp án

Phương án CC-B sai vì lấy ngày xử lý 06/08 thay cho ngày công 14/07. Ngày 14/07 thuộc NV-07/A, nên phần chênh phải về CC-A:

~~~text
OT-07 = 2 giờ × 75.000 = 150.000 VND
Assignment tại ngày công = NV-07/A
Cost center = CC-A
Bảng bổ sung = RET-07
Ngày ghi sổ delta = 06/08
~~~

Giữ nguyên L-07 đã khóa 9.700.000. RET-07 chỉ thêm 150.000. JL-RET-07 ghi Nợ chi phí CC-A, Có lương phải trả 150.000 ngày 06/08; BK-RET-07 trả 150.000 ngày 07/08.

| Góc nhìn | CC-A, VND | CC-B, VND | Tổng, VND |
|---|---:|---:|---:|
| Chi phí tháng làm việc ban đầu | 4.400.000 | 5.300.000 | 9.700.000 |
| Phần hồi tố OT-07 | 150.000 | 0 | 150.000 |
| Tháng làm việc sau hồi tố | 4.550.000 | 5.300.000 | 9.850.000 |

| Kỳ ghi sổ | Chi phí của phạm vi ca, VND |
|---|---:|
| Tháng 7 | 9.700.000 |
| Tháng 8 | 150.000 |
| Tổng | 9.850.000 |

Không có bảng lương thường kỳ tháng 8 trong dữ kiện. Không thêm một nghĩa vụ khác vào bảng trên. Không cấp lại quyền sửa hồ sơ hiện tại cho QL-A chỉ vì QL-A xác nhận công lịch sử.

### Bài 7 — Đáp án

Sau OFF-07, tạm ứng còn 0 và lương phải trả còn 8.700.000. Sau BK-07, khoản phải trả này bằng 0. Sau phát sinh hồi tố 150.000 và BK-RET-07 ngày 07/08, phải trả lại bằng 0; tạm ứng vẫn bằng 0.

~~~text
Hai tệp lương = CHI-07 + CHI-RET-07
              = 8.700.000 + 150.000
              = 8.850.000 VND

Tiền ra gồm tạm ứng
              = 1.000.000 + 8.700.000 + 150.000
              = 9.850.000 VND
~~~

ACK CHI-07 không đủ tất toán. Cần đối chiếu kết quả thanh toán và BK-07 theo dữ kiện. Một xác nhận nhận tệp không chứng minh đã ghi Nợ lương phải trả/Có tiền gửi.

Khi OT-07 được gửi lại cùng mã và nội dung, không tạo thêm RET-07, chi phí, phải trả hoặc payment. Khi thông báo BK-RET-07 được phát lại, không lập thêm lệnh chi. Số tiền và số dư sau xử lý vẫn như trước replay.

Business reference nhận diện nghiệp vụ; message ID nhận diện lần gửi hoặc xử lý kỹ thuật. Một nghiệp vụ có thể được vận chuyển nhiều lần. Nếu dùng message ID mới làm lý do tạo khoản chi mới, retry có thể gây trả trùng.

Kiểm idempotency phải bao gồm tác động ở các bước sau. Việc API không tạo thêm một record tiếp nhận không tự chứng minh workflow khác không tạo thêm tệp chi. Khi timeout, tra trạng thái theo business reference trước khi quyết định gửi lại hoặc xử lý tiếp.

### Bài 8 — Đáp án

| Mốc | A | B | Tổng |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 có hiệu lực | 9 | 7 | 16 |

Không được báo 18 chỉ vì NV-07 có hai dòng assignment history. Cần chọn hiệu lực tại ngày báo cáo và đếm người theo định nghĩa đã chốt. Các người nền chỉ phục vụ headcount, không thêm vào bảng lương HR-07.

INC-07 là lỗi phạm vi quyền B đã được xác định. Không chữa bằng đổi CC-B thành CC-A. Phải sửa phạm vi quyền được duyệt rồi dùng phiên mới kiểm B được phép và A vẫn bị từ chối lúc 09:00, giữ cả bằng chứng B bị từ chối lúc 08:10.

BI-A chỉ thấy số tổng hợp A; BI-AB thấy A và B; BI-0 không thấy dữ liệu. Cả ba không được xem lương cá nhân, kể cả qua export. Kiểm count không phải lý do mở quyền xem lương.

TV-07 thử trên bản sao riêng từ 00:00 ngày 01/09: U-07 không được đăng nhập hoặc giao dịch, lịch sử chỉ dành cho người có quyền lưu trữ. Không xóa lịch sử mapping và không phát sinh thêm lương để thực hiện phép kiểm này.

## 22. Những câu hỏi cần trả lời trước khi xác nhận bảng ánh xạ

Một bảng mapping có thể nhìn rất đầy đủ nhưng vẫn thiếu căn cứ để chạy. Trước khi xác nhận, người thực hiện phải trả lời được các câu hỏi sau:

- Dòng này nói về một người, một employment, một phân công hay một lần gửi message?
- Khóa thuộc hệ thống và namespace nào? Có cần client, controlling area hoặc company context để xác định duy nhất không?
- Giá trị này đúng tại ngày nào? Ngày phê duyệt, ngày hiệu lực, ngày công và kỳ ghi sổ có được giữ riêng không?
- Nguồn nào có thẩm quyền? Rule nào đang chạy và đọc field nào?
- Thiếu hoặc mơ hồ thì bị chặn ở đâu? Ai được xác nhận sửa và bỏ chặn?
- Có readback lịch sử và kiểm replay ở mức nghiệp vụ chưa?
- Có truy được từ đầu vào qua chi phí, phải trả và thanh toán mà không nhân đôi dữ liệu không?
- Kết luận đang dựa trên dữ liệu mapping, quyền ứng dụng hay kết quả ghi sổ? Bằng chứng nào hỗ trợ từng kết luận?

Trong HR-07, câu trả lời phải giữ được một NV-07, hai khoảng phân công A/B đúng ngày, một company scope đã được xác nhận, CC-A/CC-B đúng nơi chịu phí và các references nghiệp vụ không bị nhân bản. Bảng mapping chỉ đủ dùng khi người nhận có thể kiểm lại những điều đó bằng khóa, hiệu lực và bằng chứng cụ thể.
