# Xác định phạm vi SAP HCM, SuccessFactors Recruiting, Onboarding, Employee Central và hệ thống trả lương

## 1. Mục tiêu: xác định ai làm gì trước khi cấu hình

Một ứng viên đã chấp nhận đề nghị tuyển dụng nhưng chưa có trong danh sách nhân viên. Một người đã có hồ sơ nhân viên nhưng chưa xuất hiện trong kỳ lương. Một kỳ lương đã tính xong nhưng chi phí chưa vào kế toán. Ba hiện tượng này xảy ra ở ba điểm bàn giao khác nhau; không thể xử lý bằng một yêu cầu chung là “đồng bộ nhân sự”.

Trong SAP Functional, cần xác định phạm vi theo quy trình nghiệp vụ, dữ liệu và kết quả phải kiểm chứng. Bài này thuộc chương **Vòng đời nhân sự**, tập trung vào việc phân chia trách nhiệm giữa SAP HCM, SAP SuccessFactors Recruiting, Onboarding, Employee Central và hệ thống trả lương. Đồng thời, bài học nối kết quả nhân sự với tài chính và kiểm soát chi phí, nơi chi phí lương, công nợ và đối tượng chịu chi phí cần được đối chiếu.

Sau bài học, người học cần:

- Phân biệt hồ sơ ứng viên, một lần ứng tuyển, quy trình onboarding, con người, quan hệ việc làm và hồ sơ tính lương.
- Xác định hệ thống nào có quyền quyết định dữ liệu nào, cho nhóm nhân viên nào và từ thời điểm nào.
- Vẽ được luồng bàn giao phù hợp kiến trúc thực tế thay vì giả định mọi doanh nghiệp sử dụng đủ năm giải pháp.
- Tách trạng thái tuyển dụng, hoàn tất tuyển vào làm, sẵn sàng tính lương, kết quả lương, kế toán và thanh toán.
- Viết tiêu chí nghiệm thu có thể kiểm chứng tại nguồn, đường tích hợp và hệ thống nhận.

Tất cả mã, ngày và số tiền trong các ca thực hành là **giả định**. Ký hiệu năm N là một năm học tập không gắn với năm vận hành cụ thể. Không có bộ dữ liệu thực hành doanh nghiệp riêng được cung cấp cho bài này. Các bảng đáp án là kết quả suy ra từ dữ kiện, không phải bằng chứng đã thao tác SAP.

## 2. Dùng tên giải pháp một cách chính xác

### 2.1. “SAP HCM” cần được làm rõ trong từng dự án

Trong trao đổi hằng ngày, SAP HCM có thể chỉ hệ quản trị nhân sự SAP đang vận hành, một nhóm chức năng nghiệp vụ hoặc một sản phẩm và phiên bản cụ thể. Khi lập phạm vi, phải ghi rõ hệ thống là SAP ERP HCM, SAP HCM for SAP S/4HANA hay một hệ khác; không suy từ việc doanh nghiệp “đã có S/4HANA” rằng toàn bộ chức năng HCM đã được triển khai trong cùng hệ.

Một ví dụ về sự cần thiết của việc phân biệt là tài liệu SAP về business function cho SAP HCM for SAP S/4HANA: tính năng, release và điều kiện sử dụng được mô tả riêng. Đây là thông tin phải kiểm tra theo sản phẩm thực tế, không được chuyển thành giả định mọi khách hàng có sẵn cùng phạm vi. [SAP Help — Business Function for SAP HCM for SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/c7f3aa61dcca48a88acd6976b95741ce.html)

Trong bài, “SAP HCM phía nhận” chỉ hệ HCM được nêu trong một phương án minh họa. Khi áp dụng, thay bằng tên sản phẩm, release, client và phạm vi triển khai đã xác nhận.

### 2.2. Tên nhóm giải pháp không thay thế một bản đồ trách nhiệm

SAP SuccessFactors là một bộ giải pháp. Việc có tài khoản đăng nhập hoặc nhìn thấy một trang hồ sơ không chứng minh Recruiting, Onboarding, Employee Central và Employee Central Payroll đều đã được sử dụng đầy đủ.

Tương tự, **Employee Central** và **Employee Central Payroll** là hai phạm vi cần phân biệt. Một bên quản lý core HR theo thiết kế triển khai; một bên xử lý payroll. Không dùng từ viết tắt “EC” cho cả hai trong tài liệu bàn giao. Có thể quy ước:

| Tên trong bài | Cách viết ngắn |
|---|---|
| SAP SuccessFactors Recruiting | Recruiting |
| SAP SuccessFactors Onboarding | Onboarding |
| SAP SuccessFactors Employee Central | EC |
| SAP SuccessFactors Employee Central Payroll | ECP |
| Hệ thống thực hiện tính lương đã xác nhận | Payroll |

Payroll có thể là ECP, payroll trong hệ SAP HCM phù hợp hoặc hệ của nhà cung cấp khác. Tên nền tảng và nhà cung cấp phải được xác nhận trước khi chọn tài liệu tích hợp.

### 2.3. Bốn khái niệm dùng để mô tả trách nhiệm

| Khái niệm | Ý nghĩa khi xác định phạm vi |
|---|---|
| System of record | Nguồn có thẩm quyền đối với một nhóm dữ liệu trong phạm vi đã định |
| Hệ thống thực hiện quy trình | Nơi các bước nghiệp vụ và phê duyệt được xử lý |
| Hệ thống nhận bản sao | Nhận dữ liệu để sử dụng, không mặc nhiên có quyền sửa giá trị gốc |
| Hệ thống tạo kết quả | Tạo ra kết quả nghiệp vụ như kết quả lương hoặc chứng từ kế toán |

Một hệ thống có thể giữ nhiều vai trò, nhưng phải chỉ rõ trên từng loại dữ liệu. Ví dụ EC có thể là nguồn chính của Job Information; payroll là nơi tính kết quả lương; Finance là nơi ghi nhận journal kế toán. Không cần buộc tất cả dữ liệu trong toàn bộ vòng đời nhân sự có một nguồn duy nhất.

## 3. Ranh giới của từng giải pháp

### 3.1. Recruiting: từ nhu cầu tuyển đến quyết định tuyển

SAP SuccessFactors Recruiting hỗ trợ tạo và quảng bá vị trí tuyển dụng, quản lý trải nghiệm ứng viên, lựa chọn ứng viên, đề nghị tuyển dụng và kết thúc quy trình tuyển. Cấu hình cốt lõi gồm job requisition, candidate profile, job application và job offer. [SAP Help — SAP SuccessFactors Recruiting](https://help.sap.com/docs/PRODUCT_ID/8477193265ea4172a1dda118505ca631), [SAP Help — Getting Started with Recruiting Configuration](https://help.sap.com/docs/successfactors-recruiting/setting-up-and-maintaining-sap-successfactors-recruiting/getting-started-with-recruiting-configuration)

Những đối tượng này phục vụ các câu hỏi khác nhau:

| Đối tượng | Câu hỏi nghiệp vụ |
|---|---|
| Job requisition | Doanh nghiệp cần tuyển cho nhu cầu nào, ai duyệt và ai phụ trách? |
| Candidate profile | Ứng viên là ai và có những thông tin gì phục vụ tìm kiếm, tuyển chọn? |
| Job application | Người đó ứng tuyển vào nhu cầu cụ thể nào và đang ở bước nào? |
| Offer | Đề nghị tuyển dụng nào đã được lập, duyệt và trao đổi với ứng viên? |

Candidate profile không đồng nghĩa với một lần ứng tuyển. SAP mô tả candidate profile là hồ sơ có thể tồn tại độc lập với requisition; cả ứng viên nội bộ và bên ngoài đều có thể có hồ sơ ứng viên. [SAP Help — Candidate Profile in SAP SuccessFactors](https://help.sap.com/docs/successfactors-recruiting/setting-up-and-maintaining-sap-successfactors-recruiting/candidate-profile-in-sap-successfactors)

Vì vậy, nếu một người ứng tuyển hai vị trí, không được tự kết luận cần tạo hai con người trong hệ nhân sự. Cần giữ quan hệ giữa người, các lần ứng tuyển và quyết định cuối cùng. Cũng không tính tất cả candidate profile thành headcount nhân viên.

Phạm vi Recruiting cần ghi rõ có dùng career site, job posting, tích hợp kiểm tra thông tin hoặc các thành phần khác hay không. Các tên chức năng đó không tự chứng minh đã có kết nối với core HR hoặc payroll.

### 3.2. Onboarding: chuẩn bị và điều phối việc gia nhập

Onboarding tổ chức các bước chuẩn bị cho người sắp gia nhập: thu thập và rà soát dữ liệu, hồ sơ/tài liệu theo phạm vi, nhiệm vụ của quản lý và người tham gia, cùng hoạt động hỗ trợ người mới. Trong mô tả Recruit-to-Hire của SAP, Onboarding nằm giữa quyết định tuyển và các bước hire trong Employee Central. [SAP Help — Recruit-to-Hire Business Process](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/recruit-to-hire-business-process)

Các ranh giới cần ghi rõ:

- Hoàn tất một nhiệm vụ onboarding không đồng nghĩa toàn bộ quy trình hire đã hoàn tất.
- Có quyền truy cập trước ngày làm việc không đồng nghĩa đã là nhân viên hoạt động ở mọi hệ thống.
- Thu thập dữ liệu không đồng nghĩa dữ liệu đã được phê duyệt, chuyển thành hồ sơ việc làm hoặc được payroll chấp nhận.
- Nhiệm vụ giao thiết bị có thể nằm trong Onboarding về mặt điều phối, còn chứng từ bàn giao tài sản và cấp quyền kỹ thuật nằm ở hệ thống chuyên trách.

Khi dùng tài liệu hướng dẫn, phải phân biệt **Onboarding hiện hành** với **Onboarding 1.0** và các mô hình tích hợp cũ. Không sao chép cách mapping hoặc trạng thái từ tài liệu của giải pháp khác chỉ vì đều có chữ Onboarding.

### 3.3. Employee Central: quản lý dữ liệu nhân sự lõi trong phạm vi được chọn

EC là hệ core HR, chứa thông tin cần thiết để quản lý vòng đời nhân viên và liên hệ với các đối tượng nền tảng hỗ trợ. Việc đồng bộ các bảng người dùng trong suite cũng là một phạm vi riêng cần cấu hình, không nên coi mọi màn hình hồ sơ là cùng một lớp dữ liệu. [SAP Learning — Configuring HRIS Synchronization](https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/configuring-hris-synchronization-during-implementation_bfa9fc31-1bdb-4c38-a596-1d7fce476aa4)

Đối với một triển khai chọn EC làm nguồn core HR, phạm vi thường cần làm rõ các nhóm nghiệp vụ như thông tin cá nhân, quan hệ việc làm, thông tin công việc, thay đổi tổ chức và thông tin thù lao làm đầu vào. Tuy nhiên không được suy “EC là nguồn core HR” thành “mọi trường phục vụ payroll đều phải được duy trì trong EC”.

Mức lương theo thỏa thuận trong hồ sơ nhân sự khác kết quả lương của kỳ. Một khoản recurring pay component không tự chứng minh hệ đã tính đủ thuế, khấu trừ, làm tròn, truy lĩnh hoặc số tiền thực trả. Những kết quả đó phải được kiểm chứng tại hệ thống thực hiện payroll.

Position Management cũng phải có quyết định phạm vi. Nếu triển khai dựa trên position, cần kiểm quan hệ position, job, người quản lý và nhu cầu tuyển. Nếu không triển khai position theo cách đó, không bắt người học đi tìm một position chỉ vì sơ đồ mẫu có trường này.

### 3.4. SAP HCM: vai trò phụ thuộc kiến trúc đang vận hành

Trong hệ có triển khai các thành phần phù hợp, cần phân biệt quản trị hồ sơ nhân sự, quản lý tổ chức, quản lý thời gian và payroll thay vì coi tất cả là một bước.

Tài liệu SAP mô tả Personnel Administration quản lý dữ liệu liên quan nhân viên và hỗ trợ các quy trình tiếp theo, trong đó có payroll. [SAP Help — Personnel Administration](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5eb506d939414dc282a7c2b4415718aa/7e1e65a7603711da36bb000f20dac9ef.html)

Ở kiến trúc giữ SAP HCM làm nguồn core HR, các sự kiện nhân sự được quản trị tại đó trong phạm vi được chọn. Ở kiến trúc EC làm nguồn, SAP HCM có thể nhận các dữ liệu được chọn để phục vụ payroll hoặc chức năng còn lại. Một doanh nghiệp có thể đang chuyển đổi theo giai đoạn, nên phải hỏi phạm vi nhân viên và ngày chuyển nguồn.

Không dùng việc một trường vẫn sửa được về mặt kỹ thuật trong hệ nhận làm bằng chứng rằng người dùng được phép coi đó là nguồn chuẩn. Quy tắc quyền sở hữu dữ liệu phải được triển khai thành quyền, hướng dẫn vận hành và cách xử lý ngoại lệ.

### 3.5. Payroll: tính kết quả lương và các đầu ra liên quan

Trong phương án ECP được SAP mô tả, EC là system of record bắt buộc; các sự kiện HR được quản lý tại EC. Dữ liệu phục vụ payroll được sao chép hoặc được duy trì thông qua các giao diện payroll thích hợp. [SAP Help — Overview of Employee Central Payroll](https://help.sap.com/docs/successfactors-employee-central-payroll/implementing-employee-central-payroll-based-on-sap-human-capital-management-for-sap-erp-hcm/overview-of-employee-central-payroll)

Tài liệu Best Practices ECP dựa trên SAP HCM for SAP S/4HANA cũng mô tả core HR master data được duy trì trong EC và một hệ SAP HCM Payroll được dùng để xử lý payroll. Vì vậy cần xác nhận nền tảng ECP cụ thể của dự án trước khi chọn hướng dẫn thực hiện. [SAP Help — Employee Central Payroll Best Practices](https://help.sap.com/docs/successfactors-employee-central-payroll/sap-best-practices-for-sap-successfactors-employee-central-payroll-based-on-sap-human-capital-management-for-sap-s-4hana-f58334f1cb8e483b94abf0ba58b07594/employee-central-payroll-best-practices?locale=en-US&state=PRODUCTION&version=2611)

Trong một dự án, hãy ghi riêng:

| Phạm vi payroll | Kết quả phải xác định |
|---|---|
| Đầu vào hồ sơ | Ai được chọn vào kỳ, dữ liệu nào có hiệu lực |
| Đầu vào thời gian | Nguồn giờ làm, nghỉ, kết quả đánh giá thời gian nếu có |
| Cấu hình tính | Quy tắc và thành phần lương trong phạm vi quốc gia/nhóm nhân viên |
| Tính lương | Kết quả theo người, kỳ và lần chạy liên quan |
| Kiểm soát và duyệt | Ai kiểm lỗi, chấp thuận và đóng kỳ theo quy trình |
| Hậu xử lý | Phiếu lương, kế toán, thanh toán, báo cáo theo phạm vi đã thống nhất |

Bài học không đưa tỷ lệ thuế, bảo hiểm hoặc quy định pháp luật cụ thể. Những phần đó cần được xác định theo quốc gia, thời điểm, phạm vi localization và yêu cầu đã được xác nhận của dự án.

### 3.6. Hệ thống trả lương khác và các hệ liên quan

Doanh nghiệp có thể dùng nhà cung cấp payroll khác. Khi đó EC hoặc SAP HCM có thể cấp một phần đầu vào, còn nhà cung cấp thực hiện tính và trả về kết quả theo hợp đồng dữ liệu. Sự tồn tại của API hay file xuất chưa chứng minh đã có sẵn một quy trình hoàn chỉnh cho mọi nhà cung cấp.

Nguồn dữ liệu thời gian cũng cần có quyết định riêng. Ví dụ tài liệu SAP nêu một khả năng sao chép time data sang third-party payroll với các điều kiện của chức năng đó; không suy rằng mọi tích hợp payroll bên ngoài dùng chung monitor hoặc cùng cơ chế. [SAP Help — Enabling Time Data Replication to Third-party Payroll](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/enabling-time-data-replication-to-third-party-payroll?locale=en-US&state=PRODUCTION&version=2611)

Ngoài các hệ HR, có thể cần Finance/CO, hệ danh tính và cấp quyền, hệ quản lý thiết bị hoặc ngân hàng. Trong phạm vi bài, các hệ này được nhận diện là điểm bàn giao; không mặc định chúng được triển khai bằng một sản phẩm cụ thể.

## 4. Không áp một chuỗi hệ thống cho mọi doanh nghiệp

### 4.1. Ba câu hỏi quyết định kiến trúc

1. Nguồn core HR của từng nhóm nhân viên nằm ở đâu?
2. Hệ nào thực hiện payroll cho từng nhóm và từng quốc gia?
3. Hệ nào thực hiện hire chính thức, nhận kết quả onboarding và trả trạng thái về?

Trả lời ba câu này trước khi vẽ mũi tên. Một đường nối có thể là tích hợp trực tiếp được hỗ trợ, qua middleware, qua nhà cung cấp hoặc một bước vận hành có kiểm soát. Mọi trường hợp đều cần định nghĩa dữ liệu và bằng chứng thành công.

### 4.2. Một số phương án cần phân biệt

| Phương án minh họa | Nguồn core HR | Payroll | Điểm cần làm rõ |
|---|---|---|---|
| Giữ SAP HCM làm nguồn | SAP HCM cho nhóm đã xác định | Payroll đang vận hành phù hợp | Dữ liệu talent và onboarding bàn giao vào core HR bằng cách nào |
| Chọn EC làm nguồn, giữ payroll SAP hiện có | EC cho nhóm đã chuyển đổi | SAP HCM payroll phù hợp | Mapping, ngày bắt đầu truyền, trường còn duy trì tại payroll |
| Chọn EC và ECP | EC | ECP | Phạm vi P2P, dữ liệu payroll bổ sung, thời gian và hậu xử lý |
| Chọn EC, payroll ngoài SAP | EC | Nhà cung cấp/hệ khác | Hợp đồng dữ liệu, lịch gửi, kết quả phản hồi và đối chiếu |
| Triển khai theo nhóm hoặc giai đoạn | Phân chia được ghi rõ | Có thể nhiều hệ | Chống chồng lấn quyền sở hữu và trùng population |

Các hàng là phương án để phân tích, không phải khuyến nghị mua sắm hoặc khẳng định mọi tổ hợp đều có cùng tích hợp tiêu chuẩn. Khả năng hỗ trợ cần được xác nhận theo sản phẩm, phiên bản và integration guide phù hợp.

### 4.3. Recruiting có thể bàn giao trực tiếp sang EC

SAP có mô tả tích hợp Recruiting với employee record trong EC, cho phép chuyển dữ liệu ứng viên vào quy trình tạo nhân viên khi đã cấu hình. Vì vậy không khẳng định mọi tuyển dụng bắt buộc phải đi qua Onboarding. [SAP Help — Integration of Recruiting with Employee Records in Employee Central](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/integration-of-recruiting-with-employee-records-in-employee-central?q=default+job+information+during+rehire)

Với một doanh nghiệp chọn cả Recruiting và Onboarding, cần thống nhất đường đi cho từng loại trường hợp. Không để cùng một ứng viên được chuyển hai đường và phát sinh hai hồ sơ hire không có cơ chế liên hệ.

Trong mô tả quy trình, nên viết:

~~~text
Đối tượng áp dụng:
Điểm khởi tạo:
Điều kiện bắt đầu:
Hệ thực hiện hire:
Đường bàn giao dữ liệu:
Điều kiện phản hồi hoàn tất:
Các nhánh không đi qua luồng này:
~~~

### 4.4. Onboarding với external HRIS là một phạm vi riêng

SAP có hướng dẫn kết nối Onboarding với external HRIS. Trong phương án được mô tả, một phạm vi EC giới hạn phục vụ dữ liệu onboarding được sử dụng, dữ liệu sẵn sàng hire được xuất sang HRIS, và trạng thái hire được phản hồi sau khi xử lý ở HRIS. Điều này không trao quyền dùng EC đầy đủ ngoài phạm vi Onboarding; tài liệu cũng nêu giới hạn với Offboarding và Internal Hire của phương án đó. [SAP Help — Integration of an External HRIS with Onboarding](https://help.sap.com/docs/SAP_SUCCESSFACTORS_ONBOARDING/c94ed5fcb5fe4e0281f396556743812c/bc23d1ecf58e42f098aeba1be20a4979.html?q=external+HRIS)

Do đó, hai kết luận sau đều cần tránh: “có Onboarding thì chắc chắn EC đã là core HR toàn doanh nghiệp” và “không dùng EC làm core HR thì không thể dùng Onboarding”. Hãy xác định đúng phương án và giới hạn.

### 4.5. Không suy chiều tích hợp từ một sơ đồ tổng quát

Chiều của dữ liệu phụ thuộc loại đối tượng và quyền sở hữu. Hồ sơ nhân viên có thể đi từ EC sang payroll, trong khi kết quả lương được tạo ở payroll; danh mục cost center có thể có nguồn quản trị khác đã được doanh nghiệp chọn.

Một mũi tên hai chiều giữa hai hộp không giải thích trường nào được gửi, trường nào được nhận và ai được sửa. Thay vì chỉ ghi “EC ↔ HCM”, lập danh sách luồng có định danh, dữ liệu, chiều và điều kiện kích hoạt riêng.


## 5. Lập ma trận quyền sở hữu dữ liệu

### 5.1. Quyền sở hữu phải đủ chi tiết

Không ghi một dòng “dữ liệu nhân sự: EC”. Cách ghi này chưa cho biết địa chỉ, ngân hàng, lương thỏa thuận, kết quả tính lương và cost center do ai duy trì. Cũng chưa cho biết hệ nào là nguồn cho nhân viên chưa chuyển đổi.

Một ma trận cần có:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Dữ liệu hoặc nhóm trường | Tên nghiệp vụ, trường/đối tượng liên quan khi đã biết |
| Population | Nhóm nhân viên hoặc hồ sơ áp dụng |
| Nguồn có thẩm quyền | Hệ thống quyết định giá trị |
| Người chịu trách nhiệm nghiệp vụ | Nhóm xác nhận tính đúng của dữ liệu |
| Hệ thống nhận | Các nơi dùng bản sao hoặc kết quả |
| Chiều và thời điểm | Theo sự kiện, lịch chạy hoặc mốc xử lý |
| Ngày hiệu lực | Khi giá trị có ý nghĩa nghiệp vụ |
| Quy tắc sửa | Sửa tại đâu, xử lý trường hợp khẩn cấp thế nào |
| Bằng chứng | Cách xác nhận đã nhận và sử dụng đúng |

Hệ thống là nơi giữ dữ liệu; con người hoặc bộ phận vẫn cần chịu trách nhiệm xác nhận. “Integration team quản lý” không thay được quyết định của HR về ngày hire hay của Finance về đối tượng chịu chi phí.

### 5.2. Ma trận minh họa cho một phương án EC làm nguồn

Bảng dưới đây là **thiết kế giả định**, không phải mặc định áp dụng cho mọi khách hàng:

| Dữ liệu | Nguồn theo giả định | Nơi sử dụng | Kiểm chứng chính |
|---|---|---|---|
| Nhu cầu tuyển và quy trình ứng tuyển | Recruiting | Recruiting, bàn giao hire | Đúng requisition/application đã được chọn |
| Dữ liệu thu thập trong onboarding | Onboarding trong giai đoạn chuẩn bị | Core HR theo mapping được duyệt | Giá trị đã rà soát, không lấy mọi trường tùy tiện |
| Hồ sơ cá nhân được xác nhận sau hire | EC | Payroll và các hệ được phép nhận | Đúng người, đúng trường, đúng quy tắc cập nhật |
| Job Information và quan hệ việc làm | EC | Payroll, báo cáo, hệ liên quan | Đúng hiệu lực, pháp nhân, trạng thái và tổ chức |
| Lương thỏa thuận và khoản đầu vào được giao cho EC | EC | Payroll | Đúng số tiền, tiền tệ, tần suất, ngày hiệu lực |
| Trường payroll chưa đưa vào phạm vi EC | Payroll theo quyết định cụ thể | Payroll | Có chủ sở hữu và không bị luồng khác ghi đè |
| Kết quả lương kỳ | Payroll | Nhân viên, kiểm soát lương, kế toán | Đúng kỳ/lần chạy, đầy đủ khoản và trạng thái |
| Danh mục cost center | Finance/CO theo giả định | EC, Payroll, hạch toán | Mã hợp lệ, hiệu lực và mapping |
| Chứng từ hạch toán lương | Finance | Finance/CO, báo cáo | Tài khoản, số tiền, ngày, đối tượng chịu chi phí |
| Kết quả thanh toán | Hệ thanh toán/ngân hàng theo thiết kế | Payroll/Finance để đối chiếu | Đúng lệnh, người nhận, trạng thái thực tế |

Ví dụ trường payroll còn duy trì riêng phải ghi đến mức trường hoặc nhóm infotype liên quan của phương án đó. SAP có tài liệu về mở rộng phạm vi EC làm nguồn cho những infotype trước đây duy trì tại payroll, với ngày bắt đầu truyền riêng. Điều này cho thấy ranh giới có thể thay đổi theo giai đoạn và cần được quản lý rõ. [SAP Help — Infotype-Specific Full Transmission Start Date](https://help.sap.com/docs/successfactors-employee-central-integration-to-business-suite/replicating-employee-master-data-and-organizational-assignments-from-employee-central-to-sap-erp-hcm/infotype-specific-full-transmission-start-date)

### 5.3. Những trường hợp cần quyết định riêng

**Dữ liệu ngân hàng:** người nhập có thể là nhân viên, người duyệt có thể là HR/payroll, và hệ dùng để chi trả là payroll hoặc hệ thanh toán. Ma trận phải nói rõ giá trị nào đã được xác nhận và thời điểm được đưa vào lệnh thanh toán. Không đồng nhất quyền nhập với quyền quyết định.

**Người quản lý:** dữ liệu có thể phục vụ sơ đồ tổ chức, workflow và phân quyền. Cần kiểm tra người quản lý tồn tại và thuộc phạm vi nhận. Một lỗi tham chiếu có thể làm một phần tổ chức chưa hoàn tất dù bản ghi cá nhân đã nhận.

**Cost center:** cost center trên job hoặc hồ sơ nhân sự không tự chứng minh mọi chi phí payroll sẽ vào cùng một nơi. Cần kiểm thiết kế phân bổ và account assignment của kết quả hạch toán. Tách mã danh mục khỏi quy tắc phân bổ số tiền.

**Mức thù lao:** số tiền 30 có thể mang nghĩa 30 triệu theo tháng hoặc một số tiền theo tần suất khác. Mapping chỉ số tiền mà thiếu currency/frequency tạo ra dữ liệu có vẻ hợp lệ nhưng sai ý nghĩa.

### 5.4. Kiểm soát sửa dữ liệu tại hệ nhận

Trong luồng một chiều, sửa trực tiếp giá trị thuộc quyền nguồn tại hệ nhận có thể bị ghi đè ở lần truyền tiếp theo hoặc khiến dữ liệu lệch nhau. Quy trình xử lý cần chỉ rõ:

1. Xác minh giá trị sai ở nguồn hay chỉ bị biến đổi sai trên đường truyền.
2. Sửa nguồn nếu dữ liệu nghiệp vụ gốc sai.
3. Sửa mapping hoặc xử lý tích hợp nếu nguồn đúng nhưng hệ nhận sai.
4. Dùng quy trình ngoại lệ đã được thiết kế nếu cần can thiệp tạm thời.
5. Ghi lại cách đưa các hệ về đồng nhất và kiểm lại sau lần truyền tiếp theo.

Không đề xuất “khóa không cho đồng bộ nữa” như cách xử lý mặc định. Việc ngừng luồng có thể giữ nguyên các lỗi khác và bỏ sót thay đổi sau đó.

## 6. Định danh: một người không đồng nghĩa một mã ở mọi nơi

### 6.1. Các lớp định danh phải liên hệ được

| Lớp | Ví dụ định danh cần liên hệ |
|---|---|
| Tuyển dụng | Requisition ID, Candidate ID, Application ID |
| Onboarding | Định danh quy trình/khóa nghiệp vụ phù hợp tích hợp |
| Con người | Khóa person trong core HR |
| Quan hệ việc làm | Khóa xác định employment theo mô hình |
| Tài khoản người dùng | User ID/username theo hệ thống |
| Payroll | Personnel number hoặc khóa nhân viên của payroll |
| Tích hợp | Message ID, request ID, correlation ID |

Đây là các lớp khái niệm để phân tích, không phải quy định tất cả sản phẩm dùng cùng tên trường. Khi đặc tả, ghi tên kỹ thuật và ý nghĩa của khóa trong từng API hoặc giao diện.

Không dùng tên hoặc email làm khóa duy nhất để ghép người. Tên có thể trùng; email cá nhân có thể thay đổi hoặc chuyển sang email công ty; cùng một người có thể có nhiều application hoặc nhiều quan hệ việc làm.

### 6.2. Quan hệ person, employment và personnel number

Một người có thể có lịch sử việc làm, tái tuyển hoặc nhiều quan hệ việc làm theo phạm vi giải pháp. Không tự giả định quan hệ một người = một employment = một personnel number trong mọi tình huống.

Đối với tích hợp EC sang SAP ERP HCM được SAP mô tả, một employment mới trong EC dẫn đến personnel number mới ở hệ nhận. Quy tắc này phải được đọc trong đúng phạm vi tích hợp; nó không cho phép lấy Candidate ID làm PERNR hoặc coi tất cả khóa tự bằng nhau. [SAP Help — How Replication of Employments Results in Personnel Numbers](https://help.sap.com/docs/successfactors-employee-central-integration-to-business-suite/replicating-employee-master-data-and-organizational-assignments-from-employee-central-to-sap-erp-hcm/how-replication-of-employments-from-employee-central-results-in-personnel-numbers-in-sap-erp-hcm?state=PRODUCTION)

Với tái tuyển, cần quyết định là quay lại quan hệ cũ hay tạo quan hệ mới theo quy trình được hỗ trợ. Với chuyển quốc gia, concurrent employment hoặc global assignment, phải dùng kịch bản và hướng dẫn tương ứng. Không biến một thao tác “đổi company” đơn giản trong ví dụ thành quy tắc cho mọi chuyển đổi pháp nhân.

### 6.3. Bảng liên hệ khóa dùng trong kiểm thử

Ví dụ giả định:

| Đối tượng | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Requisition | REQ-101 | Nhu cầu tuyển đã được duyệt |
| Candidate | CAND-751 | Hồ sơ ứng viên |
| Application | APP-301 | Lần ứng tuyển được chọn |
| Onboarding | ONB-501 | Định danh theo thiết kế bài học |
| Person | PER-1001 | Một người trong core HR |
| Employment | EMP-1001 | Quan hệ việc làm thuộc ca |
| User | USR-1001 | Tài khoản liên quan theo giả định |
| Payroll employee | 700101 | Khóa tại payroll trong ca |
| Correlation | COR-HIRE-1001 | Dấu vết liên kết lần bàn giao |

Các mã được cố ý đặt khác nhau để người học kiểm tra quan hệ thay vì so sánh chuỗi ký tự. Không dùng bảng này làm mẫu định dạng hoặc quy tắc cấp số của SAP.

### 6.4. Khởi động lại và gửi lại cần tránh tạo trùng

Cùng một sự kiện có thể được gửi lại khi lỗi mạng, thay đổi dữ liệu hoặc xử lý lại. Hợp đồng tích hợp cần xác định điều kiện nhận ra bản ghi đã tồn tại và cách cập nhật đúng đối tượng.

Đặc biệt, không coi một Message ID mới là một nhân viên mới. Message ID định danh lần truyền; người và employment có khóa nghiệp vụ riêng. Với Onboarding, cần xác định đúng khóa ổn định theo phương án và release trước khi thiết kế xử lý restart hoặc gửi lại.

Kiểm thử phải có một lần gửi lại có chủ đích trong môi trường học tập. Kết quả mong đợi là cùng người, cùng quan hệ việc làm được nhận diện theo thiết kế; không tăng số hồ sơ chỉ vì nhận lần thứ hai.

## 7. Thời điểm hiệu lực và thời điểm xử lý

### 7.1. Tách ít nhất năm loại thời điểm

| Thời điểm | Ví dụ ý nghĩa |
|---|---|
| Ngày nghiệp vụ có hiệu lực | Ngày hire, ngày thay đổi công việc hoặc mức lương |
| Thời điểm nhập/sửa | Khi người dùng ghi nhận dữ liệu |
| Thời điểm phê duyệt | Khi quy trình được chấp thuận |
| Thời điểm truyền và nhận | Khi thông điệp đi qua tích hợp |
| Kỳ/lần xử lý | Kỳ payroll, lần chạy và ngày hạch toán liên quan |

Một thay đổi nhập ngày 20 nhưng có hiệu lực ngày 16 không được diễn giải như thay đổi bắt đầu ngày 20 chỉ vì đó là ngày truyền. Ngược lại, một thay đổi có hiệu lực tháng sau không nhất thiết được áp dụng vào kết quả payroll tháng này.

Không nói “dữ liệu mới nhất đúng” nếu chưa chỉ rõ đang xét theo ngày nào. Màn hình xem hiện tại và dữ liệu được dùng cho kỳ trước có thể khác nhau một cách hợp lệ.

### 7.2. Hệ nhận cần hiểu dữ liệu theo thời gian

Tài liệu CompoundEmployee API phân biệt effective-dated delta và period-based delta. Một bên phục vụ hệ nhận lưu và xử lý các khoảng hiệu lực; bên kia hướng đến dữ liệu phù hợp kỳ đánh giá, bao gồm những thay đổi hồi tố có liên quan. Không coi mọi lần lấy delta chỉ là danh sách giá trị hiện tại. [SAP Help — Effective-Dated and Period-Based Delta Transmission](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/5bb9a5b997a843c88e769a105e4af4d4/a091a70daf7b404b83b01d00b212572c.html)

Đây là ví dụ về cơ chế tích hợp cần đọc đúng tài liệu, không phải yêu cầu mọi giao diện bắt buộc sử dụng CompoundEmployee. Nếu nhà cung cấp chỉ nhận snapshot theo ngày chốt, cần xác định cách xử lý thay đổi hồi tố và thay đổi tương lai mà snapshot đó không phản ánh đầy đủ.

### 7.3. Ngày bắt đầu truyền và chuyển nguồn

Ngày cutover, ngày bắt đầu sao chép lịch sử và ngày hiệu lực của một nhân viên là ba quyết định khác nhau. Trong tích hợp EC sang SAP ERP HCM, SAP mô tả Full Transmission Start Date ảnh hưởng phạm vi lịch sử được truyền; đó là một quyết định cần thực hiện sớm. [SAP Help — Deciding on the Full Transmission Start Date](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL_INTEGRATION_TO_SAP_BUSINESS_SUITE/a7f164924edd4dfe817b7bdc2fc4927a/deciding-on-full-transmission-start-date)

Cần trả lời trước chuyển đổi:

- Kỳ nào hệ cũ hoàn tất và giữ trách nhiệm?
- Từ thời điểm nào thay đổi phải được nhập ở hệ nguồn mới?
- Lịch sử nào cần truyền và lịch sử nào chỉ tra cứu?
- Các thay đổi hồi tố trước ngày chuyển nguồn được xử lý thế nào?
- Người đã nghỉ nhưng còn điều chỉnh payroll có nằm trong phạm vi không?
- Dữ liệu mở, lỗi đang chờ và yêu cầu tương lai được xử lý ra sao?

Không gọi một lần initial load thành công là hoàn tất cutover nếu chưa kiểm các thay đổi phát sinh sau mốc trích xuất.

## 8. Trạng thái ở từng hệ không thể thay thế nhau

### 8.1. Các mốc cần kiểm chứng độc lập

| Mốc nghiệp vụ | Bằng chứng cần có |
|---|---|
| Quyết định tuyển đã đạt điều kiện bàn giao | Application/offer và trạng thái trong Recruiting |
| Onboarding đã được khởi tạo | Quy trình đúng ứng viên, đúng người tham gia và dữ liệu đầu vào |
| Dữ liệu sẵn sàng hire | Các bước kiểm tra/phê duyệt tương ứng trong thiết kế |
| Hire đã hoàn tất ở core HR | Hồ sơ người và employment đúng trạng thái/ngày hiệu lực |
| Đã nhận vào payroll | Hồ sơ đích và dữ liệu bắt buộc được chấp nhận |
| Sẵn sàng tính lương | Đáp ứng điều kiện chọn kỳ và đầu vào theo quy trình |
| Payroll đã có kết quả | Kết quả đúng người, kỳ/lần chạy và trạng thái |
| Đã hạch toán | Chứng từ hoặc trạng thái hậu xử lý được xác nhận ở Finance |
| Đã thanh toán | Trạng thái lệnh và phản hồi thanh toán thực tế theo quy trình |

Nhãn trạng thái cụ thể phụ thuộc sản phẩm và cấu hình. Bảng mô tả ý nghĩa cần xác minh, không quy định phải có một trường chung tên “Completed” trong mọi hệ.

### 8.2. Một dấu thành công trên middleware chưa đủ

Cần phân biệt:

1. Thông điệp đã được tạo.
2. Đường truyền hoặc endpoint đã tiếp nhận.
3. Dữ liệu đã qua kiểm tra nghiệp vụ.
4. Hệ đích đã ghi đúng hồ sơ.
5. Quy trình tiếp theo đã sử dụng đúng dữ liệu.

Có trường hợp hệ đích trả thành công ở bước tiếp nhận nhưng một yêu cầu tổ chức còn chờ xử lý. SAP mô tả staging và các trạng thái xử lý riêng cho organizational assignment replication. Vì vậy phải đọc thông tin xác nhận phù hợp, không chỉ xem một dòng truyền thông. [SAP Help — Staging Area for Organizational Assignment Replication](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL_INTEGRATION_TO_SAP_BUSINESS_SUITE/a7f164924edd4dfe817b7bdc2fc4927a/910ab162875646d6bf06228ac8cb4c3b.html)

Đối với tích hợp EC sang SAP ERP HCM, Data Replication Monitor hỗ trợ xem trạng thái, cảnh báo và lỗi nhận được qua thông báo/xác nhận. Công cụ này phải được dùng trong phạm vi tích hợp mà tài liệu mô tả; không mặc định nó theo dõi mọi nhà cung cấp payroll. [SAP Help — Employee Central Data Replication Monitor](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL_INTEGRATION_TO_SAP_BUSINESS_SUITE/a7f164924edd4dfe817b7bdc2fc4927a/8dc90c9d124743e1b605953debc87e6a.html)

### 8.3. Tách hoàn tất hire khỏi hoạt động trong ngày hiện tại

Một hồ sơ hire tương lai có thể đã hoàn tất các bước quản trị nhưng chưa có hiệu lực làm việc hôm nay. Nếu báo cáo headcount xét theo ngày, cần dùng trạng thái và hiệu lực đúng ngày đó. Không lấy số lượng pending hire hoặc số hồ sơ chuẩn bị onboarding cộng vào active headcount một cách tùy ý.

Tương tự, người đã nghỉ có thể còn khoản điều chỉnh sau nghỉ. Việc không còn active không tự chứng minh mọi dữ liệu payroll hoặc kế toán của người đó phải biến mất.

### 8.4. Payroll, hạch toán và thanh toán là ba kết quả khác nhau

SAP mô tả Posting to Accounting là giao diện đánh giá thông tin từ payroll result, tạo tài liệu tổng hợp và thực hiện ghi nhận vào các thành phần kế toán. Như vậy, tính được payroll result chưa tự chứng minh đã có bút toán Finance. [SAP Help — Posting to Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c6c3ffd90792427a9fee1a19df5b0925/5f3ac2531bb9b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest)

Đã hạch toán nghĩa vụ phải trả cũng chưa chứng minh tiền đã đến tài khoản người nhận. Phạm vi cần có người chịu trách nhiệm cho mỗi bước và khóa liên hệ giữa kết quả payroll, posting run/chứng từ và lệnh thanh toán.

## 9. Hợp đồng bàn giao dữ liệu

### 9.1. Một giao diện cần nhiều hơn tên API

Một bản mô tả hữu ích phải có:

~~~text
Mã luồng và mục đích nghiệp vụ:
Hệ nguồn / hệ nhận:
Population và trường hợp được chọn:
Điều kiện bắt đầu:
Dữ liệu bắt buộc:
Khóa người / employment / sự kiện:
Mapping giá trị và mã danh mục:
Quy tắc ngày hiệu lực và lịch sử:
Cách nhận biết thay đổi, gửi lại và hủy:
Lịch chạy, thời hạn xử lý và thời điểm chốt:
Phản hồi kỹ thuật:
Phản hồi chấp nhận nghiệp vụ:
Nơi theo dõi lỗi:
Người sửa nguồn, người sửa mapping, người xử lý lại:
Bằng chứng đối chiếu:
~~~

Tên API, package hay middleware chỉ được điền sau khi biết phương án. Không chọn một endpoint trong tài liệu của kiến trúc cũ rồi gọi đó là tiêu chuẩn cho mọi dự án mới.

### 9.2. Mapping cần giữ nguyên ý nghĩa

Ví dụ các cặp dữ liệu cần xét cùng nhau:

| Dữ liệu | Thông tin đi kèm cần kiểm |
|---|---|
| Số tiền thù lao | Tiền tệ, tần suất, pay component và hiệu lực |
| Cost center | Mã, phạm vi tổ chức, hiệu lực và mapping về hệ đích |
| Legal entity/company | Ý nghĩa pháp nhân, mapping với tổ chức payroll/kế toán |
| Người quản lý | Khóa tham chiếu và tính tồn tại trong hệ nhận |
| Ngày hire | Ý nghĩa nghiệp vụ, định dạng, không dùng ngày truyền thay thế |
| Trạng thái | Mã nguồn, điều kiện chuyển và trạng thái đích tương ứng |

SAP mô tả bước mapping các trường Employee Central bắt buộc với Recruiting để truyền dữ liệu sang Onboarding. Mapping phải đồng bộ với data model; sự tồn tại của các template không thay cho kiểm tra dữ liệu mẫu. [SAP Help — Mapping Data from Recruiting with Employee Central Entities](https://help.sap.com/docs/SAP_SUCCESSFACTORS_ONBOARDING/c94ed5fcb5fe4e0281f396556743812c/206e07fdf1e9495586f02b08bb2580f3.html)

Ở luồng EC sang SAP ERP HCM, tài liệu cũng mô tả field mapping để chương trình lấy đúng trường EC cho trường đích. Đây là một cấu hình riêng của luồng, không phải cứ tên nhãn giống nhau là tự nhận đúng. [SAP Help — Defining Field Mapping for Employee Data](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL_INTEGRATION_TO_SAP_BUSINESS_SUITE/a7f164924edd4dfe817b7bdc2fc4927a/f8be1e40af184514a1299fab4ea08552.html)

### 9.3. Quyền và dữ liệu nhạy cảm là một phần của phạm vi vận hành

Phạm vi phải nêu nhóm nào được xem, sửa, phê duyệt và truyền các loại dữ liệu. Dùng tài khoản kiểm thử và dữ liệu giả định khi luyện tập; không đưa danh sách ngân hàng hoặc định danh cá nhân thật vào báo cáo lỗi không có nhu cầu truy cập.

Một technical user nhìn thấy thiếu trường có thể do quyền, không nhất thiết trường nguồn trống. Bằng chứng cần phân biệt dữ liệu không tồn tại, dữ liệu không thuộc phạm vi truy vấn và dữ liệu không được phép đọc.

Bản ghi lỗi nên ưu tiên mã hồ sơ giả định hoặc khóa được phép dùng, trường lỗi và thời điểm. Không cần sao chép toàn bộ payload chứa thông tin cá nhân để chứng minh một mã cost center không hợp lệ.


## 10. Ca giả định EL001-A: xác định phạm vi cho một nhân viên mới

### 10.1. Dữ kiện kiến trúc

Doanh nghiệp giả định chọn:

- Recruiting quản lý nhu cầu tuyển, application và offer.
- Onboarding thu thập thông tin và điều phối chuẩn bị gia nhập.
- EC là nguồn core HR của nhóm nhân viên trong ca.
- Một hệ payroll SAP đã được xác nhận phù hợp nhận dữ liệu từ EC; gọi ngắn là PAY.
- Finance/CO nhận kết quả hạch toán lương.
- Hệ thanh toán riêng nhận lệnh theo quy trình đã được duyệt.

PAY là tên hệ logic của bài, không phải tên sản phẩm. Bài không giả định một API hay transaction cụ thể. Khi thực hành trên môi trường thật, cần thay bằng phương án SAP ERP HCM, SAP HCM for SAP S/4HANA hoặc ECP được giao và dùng hướng dẫn tương ứng.

Finance là nguồn danh mục cost center trong thiết kế giả định. Các mã CC-A và CC-B đã hợp lệ trong suốt tháng 06/N. Không có chuyển pháp nhân, concurrent employment, global assignment hoặc rehire trong ca này.

### 10.2. Dữ kiện nhân viên và các mốc

Nhân viên có các khóa REQ-101, CAND-751, APP-301, ONB-501, PER-1001, EMP-1001, USR-1001 và payroll employee 700101 như bảng trước.

| Mốc | Sự kiện theo dữ kiện |
|---|---|
| 10/05/N | Quyết định tuyển đạt điều kiện bàn giao; ngày vào làm dự kiến 01/06/N |
| 11/05/N | Onboarding được khởi tạo cho APP-301 |
| 25/05/N | Dữ liệu được rà soát; hire đã hoàn tất trong core HR với hiệu lực 01/06/N |
| 26/05/N | PAY nhận và chấp nhận dữ liệu hire tương lai |
| 01/06/N | Quan hệ việc làm bắt đầu có hiệu lực theo dữ kiện |
| 10/06/N | Nhập thay đổi có hiệu lực từ 16/06/N |
| 11/06/N | PAY nhận thay đổi tương lai |
| 25/06/N | Chốt đầu vào theo quy trình giả định |
| 30/06/N | Xét kết quả payroll và các bước hậu xử lý của tháng 06/N |

Dữ liệu có hiệu lực:

| Khoảng hiệu lực | Lương cơ bản theo tháng | Khoản cố định theo tháng | Cost center |
|---|---:|---:|---|
| 01/06/N–15/06/N | 30 | 2 | CC-A |
| Từ 16/06/N | 36 | 2 | CC-B |

Đơn vị là triệu VND. Chỉ để tính minh họa, tháng được chia thành hai nửa bằng nhau 15/30 và 15/30. Không có vắng mặt, overtime hay khoản bổ sung khác. Khấu trừ nhân viên giả định là 4 cho toàn tháng; chi phí bổ sung của doanh nghiệp giả định là 3, chia đều hai nửa. Đây là số quy ước, **không phải tỷ lệ hoặc phương pháp tính theo pháp luật**.

### 10.3. Xác định trách nhiệm từng mốc

| Câu hỏi | Nơi cần kiểm chứng | Kết luận mong đợi theo dữ kiện |
|---|---|---|
| Đang hire từ application nào? | Recruiting và dấu vết bàn giao | APP-301 của CAND-751 liên hệ REQ-101 |
| Người mới đã hoàn tất chuẩn bị nào? | Onboarding | Có dữ liệu và trạng thái các bước trong phạm vi |
| Hire chính thức nằm ở đâu? | EC theo thiết kế ca | PER-1001/EMP-1001, hiệu lực 01/06/N |
| PAY có nhận đủ không? | Monitor và hồ sơ PAY | Khóa 700101 liên hệ đúng EMP-1001, không trùng |
| Ngày 28/05/N đã là active trong headcount ngày đó chưa? | Báo cáo core HR theo ngày | Không tự tính active vì chỉ đã hoàn tất hire tương lai |
| Dữ liệu nào áp dụng cho nửa sau tháng? | EC, dữ liệu nhận tại PAY | Lương 36 và CC-B từ 16/06/N |
| Có thể nói đã trả tiền vì payroll có kết quả không? | Hệ thanh toán | Chưa; cần bằng chứng thanh toán riêng |

Việc PAY nhận dữ liệu ngày 26/05 không làm ngày hire thành 26/05. Việc PAY nhận thay đổi ngày 11/06 không làm lương 36 áp dụng từ 11/06.

### 10.4. Tính kết quả mong đợi để đối chiếu

Theo giả định đơn giản của ca:

~~~text
Lương cơ bản tháng 06
  = 30 × 15/30 + 36 × 15/30
  = 15 + 18
  = 33

Khoản cố định = 2
Tổng khoản thu nhập trong ca = 33 + 2 = 35

Khấu trừ nhân viên = 4
Số tiền thực nhận theo phép tính ca = 35 − 4 = 31

Chi phí bổ sung doanh nghiệp = 3
Tổng chi phí nhân sự trong ca = 35 + 3 = 38
~~~

Các thuật ngữ thu nhập, khấu trừ và chi phí ở đây chỉ mô tả các khoản đã cho. Không suy thành cấu trúc wage type hoặc cách phân loại thuế của một quốc gia.

Chi phí theo cost center:

| Cost center | Lương cơ bản | Khoản cố định | Chi phí bổ sung doanh nghiệp | Tổng chi phí |
|---|---:|---:|---:|---:|
| CC-A | 15 | 1 | 1,5 | 17,5 |
| CC-B | 18 | 1 | 1,5 | 20,5 |
| **Tổng** | **33** | **2** | **3** | **38** |

Cần giữ hai phép kiểm độc lập: số tiền phải trả nhân viên là 31 theo dữ kiện, còn chi phí doanh nghiệp là 38. Không so hai số này rồi kết luận chênh lệch 7 là lỗi tích hợp.

### 10.5. Cầu nối kế toán minh họa

Giả sử thiết kế kế toán của ca tổng hợp thành:

| Nội dung | Nợ | Có |
|---|---:|---:|
| Chi phí theo CC-A | 17,5 | 0 |
| Chi phí theo CC-B | 20,5 | 0 |
| Phải trả nhân viên | 0 | 31 |
| Phải trả các khoản khấu trừ và chi phí bổ sung | 0 | 7 |
| **Tổng** | **38** | **38** |

Số 7 gồm khấu trừ nhân viên 4 và chi phí bổ sung doanh nghiệp 3 theo giả định. Đây là bảng giải thích cân đối, không phải hướng dẫn dùng một tài khoản duy nhất hoặc tạo journal thủ công.

Kiểm chứng tại Finance cần có chứng từ thực tế, tài khoản theo thiết kế, số tiền, company code, ngày hạch toán, đối tượng chịu chi phí và tham chiếu về nguồn payroll. Số tổng 38 đúng chưa đủ nếu toàn bộ vào CC-A thay vì phân bố 17,5 và 20,5.

Nếu thanh toán nhân viên 31 thành công, trạng thái đó cần được đối chiếu với nghĩa vụ phải trả 31 theo quy trình. Nó không tự giải quyết nghĩa vụ 7 hoặc chứng minh mọi khoản hậu xử lý đã hoàn tất.

### 10.6. Các nhánh lỗi độc lập

**Nhánh A — PAY chưa nhận thay đổi có hiệu lực 16/06:**

Giả sử PAY vẫn dùng lương 30 và CC-A cho cả tháng. Khi đó tổng thu nhập trong ca là 32, net giả định là 28, tổng chi phí là 35, toàn bộ chi phí vào CC-A theo dữ kiện nhánh. So với kết quả đúng, thiếu 3 chi phí và net, đồng thời phân bổ cost center sai. Cần xác minh dữ liệu nguồn, thông điệp thay đổi và hồ sơ đích trước khi điều chỉnh.

**Nhánh B — lương đúng nhưng cost center chưa đổi:**

Tổng chi phí vẫn 38 và net vẫn 31, nhưng toàn bộ 38 vào CC-A. Tổng công ty đúng; trách nhiệm chi phí sai 20,5 giữa CC-A và CC-B. Không giải quyết bằng sửa số tiền lương vì vấn đề nằm ở thời gian hiệu lực hoặc mapping phân bổ cost center.

**Nhánh C — hồ sơ đúng nhưng chưa được chọn vào kỳ:**

EC và PAY có dữ liệu đúng nhưng không có kết quả payroll tháng 06 cho 700101. Cần kiểm phạm vi chọn, điều kiện payroll, dữ liệu bắt buộc và trạng thái xử lý theo hệ. Không tạo thêm một employee mới để làm người đó xuất hiện.

**Nhánh D — kết quả payroll đúng nhưng posting thất bại:**

PAY có kết quả đúng 38 chi phí, 31 net, nhưng Finance chưa có chứng từ được xác nhận. Phải điều tra bước posting và phản hồi Finance; không chạy lại hire hoặc Onboarding.

**Nhánh E — kết quả và posting đúng nhưng thanh toán bị từ chối:**

Có đủ payroll result và chứng từ, nhưng lệnh thanh toán không thành công. Đây là lỗi tại phạm vi thanh toán hoặc dữ liệu đầu vào có liên quan của nó. Chưa thể kết luận “đã trả lương” từ trạng thái payroll hoặc kế toán.

Mỗi nhánh chỉ dùng giả định được nêu. Không cộng các chênh lệch của năm nhánh thành một chênh lệch tổng.

## 11. Đối chiếu theo population và số lượng

### 11.1. Không dùng một số đếm cho toàn bộ vòng đời

Giả sử một đợt tuyển có 12 application đạt điều kiện chuyển sang bước chuẩn bị. Tại thời điểm chốt giả định:

| Nhóm application | Số lượng | Trạng thái nghiệp vụ |
|---|---:|---|
| Hire đã hoàn tất và đủ điều kiện bàn giao payroll trong đợt | 8 | Cần đối chiếu tiếp tại payroll |
| Còn chờ bước onboarding/hire | 2 | Chưa thuộc danh sách hire hoàn tất |
| Rút lui hoặc hủy trước hire | 1 | Không tạo nhân viên từ application này |
| Đổi ngày hire sang đợt tương lai | 1 | Theo phạm vi ca, chưa đến hạn bàn giao đợt này |
| **Tổng** | **12** | |

Theo dõi 8 trường hợp đủ điều kiện payroll:

| Kết quả tại PAY | Số lượng |
|---|---:|
| Đã nhận và chấp nhận đầy đủ | 7 |
| Lỗi nghiệp vụ tại đích | 1 |
| **Tổng phải đối chiếu** | **8** |

Với 7 trường hợp đã nhận, giả sử có 6 người có payroll result trong kỳ và 1 người chưa có vì một điều kiện xử lý phải được kiểm tra riêng. Có thể còn các bước kế toán và thanh toán chưa hoàn tất trong nhóm 6.

Không báo tỷ lệ thành công payroll là 7/12 chỉ vì hai số này có sẵn. Cần định nghĩa mẫu số:

- Hoàn tất hire trong tập application ban đầu: 8/12 = 66,67%.
- Chấp nhận hồ sơ payroll trong nhóm đến hạn: 7/8 = 87,50%.
- Có payroll result trong nhóm đã được chấp nhận theo giả định: 6/7 = 85,71%.

Các tỷ lệ phục vụ ba câu hỏi khác nhau; không thay thế nhau. Những trường hợp rút lui hoặc đổi đợt có thể là kết quả nghiệp vụ hợp lệ, không phải lỗi kỹ thuật.

### 11.2. Kiểm toàn vẹn theo khóa và giá trị

Ngoài đếm số lượng, cần kiểm:

| Cấp kiểm | Mục đích |
|---|---|
| Số lượng | Tập đến hạn có được xử lý đủ không? |
| Khóa | Có đúng người/employment và có trùng không? |
| Trường quan trọng | Ngày hire, pháp nhân, lương, tiền tệ và cost center có đúng không? |
| Thời gian | Có đủ khoảng hiệu lực cần thiết không? |
| Kết quả | Có payroll result, posting và phản hồi phù hợp không? |
| Tổng tiền | Tổng và phân bố có giải thích được không? |

Hai hệ cùng có 8 dòng không chứng minh đồng nhất: một người có thể bị thiếu trong khi người khác bị tạo trùng. Cần so tập khóa; sau đó so giá trị của các dòng tương ứng.

## 12. Bộ ca kiểm chứng phạm vi

Một kế hoạch kiểm thử nên đi theo các ranh giới có thể gây sai dữ liệu, không chỉ lặp lại màn hình.

| Ca | Điều cần chứng minh |
|---|---|
| Tuyển mới thông thường | Liên hệ từ application được chọn đến đúng hồ sơ core HR và payroll |
| Hire tương lai | Nhận trước được xử lý đúng nhưng không làm sai ngày hiệu lực |
| Thay đổi ngày bắt đầu | Các hệ dùng giá trị đã duyệt, xử lý lại không tạo trùng |
| Một người có nhiều application | Chỉ quyết định tuyển hợp lệ tạo đúng quan hệ việc làm |
| Gửi lại cùng sự kiện | Không tạo thêm person/employment ngoài thiết kế |
| Thiếu danh mục | Có lỗi rõ, không tự thay bằng giá trị mặc định không được duyệt |
| Người quản lý chưa có ở đích | Theo dõi và xử lý được quan hệ phụ thuộc |
| Thay đổi giữa kỳ | Payroll dùng đúng các khoảng hiệu lực |
| Thay đổi hồi tố | Có đường xử lý và đối chiếu kỳ/kết quả bị tác động |
| Không đến nhận việc | Xử lý đúng kịch bản được chọn, không chỉ xóa dấu vết |
| Tái tuyển hoặc chuyển quan hệ | Dùng đúng quy tắc person/employment của phương án |
| Posting hoặc thanh toán lỗi | Không nhầm thành lỗi hire; có người nhận xử lý |

Không mặc định mọi ca đều được hỗ trợ giống nhau ở tất cả phương án. Ví dụ direct Recruiting–EC, Onboarding–EC và Onboarding–external HRIS có phạm vi khác nhau. Xác nhận hỗ trợ trước, rồi định nghĩa kết quả mong đợi.

Một ca đạt yêu cầu cần có:

~~~text
Mã ca:
Kiến trúc và population:
Điều kiện ban đầu:
Dữ liệu giả định:
Hành động/sự kiện:
Kết quả mong đợi tại từng hệ:
Khóa và ngày dùng đối chiếu:
Kết quả quan sát:
Bằng chứng:
Sai lệch:
Người xử lý và trạng thái:
~~~

Nếu chưa thực hiện trên hệ thống, ghi “chưa thực hiện” ở kết quả quan sát. Không chép đáp án vào đó và gọi ca kiểm thử là PASS.

## 13. Bài thực hành xác định phạm vi

### 13.1. Đề bài

Đây là một ca độc lập, không cộng với EL001-A hoặc đợt 12 application.

Doanh nghiệp giả định có hai nhóm:

- Nhóm G1 gồm 400 người, hiện giữ SAP HCM làm nguồn core HR và tính payroll tại hệ PAY-H.
- Nhóm G2 gồm 100 người, chọn EC làm nguồn core HR từ 01/07/N; payroll của nhóm này do nhà cung cấp PAY-X xử lý.
- Recruiting được dùng cho cả hai nhóm.
- G2 dùng Onboarding; quy trình hire chính thức của G2 được hoàn tất trong EC.
- G1 chưa đưa Onboarding vào phạm vi. Quy trình tuyển đã được doanh nghiệp thiết kế bàn giao sang SAP HCM qua một giao diện riêng có kiểm soát.
- Finance là nguồn danh mục cost center cho cả hai nhóm.
- PAY-X nhận dữ liệu đã được phê duyệt, có hiệu lực trong kỳ xử lý và các thay đổi hồi tố theo hợp đồng dữ liệu.
- Hệ cấp quyền công nghệ thông tin là một hệ riêng.

Một trường hợp G2 có dữ kiện:

| Nội dung | Giá trị |
|---|---|
| Application | APP-X07 |
| Người | P-X07 theo khóa giả định |
| Ngày hire | 01/08/N |
| Hire đã hoàn tất tại EC | Ngày 20/07/N |
| Payroll đã nhận và chấp nhận | Ngày 21/07/N |
| Có kết quả payroll tháng 07/N không? | Không |
| Có kết quả payroll tháng 08/N không? | Chưa đến thời điểm kiểm tra |
| Thông báo đã cấp laptop | Có |

Một quản lý kết luận: “Tuyển dụng đã xong, PAY-X nhận thành công và đã cấp laptop nên người này phải có lương tháng 07.”

Hãy trả lời:

1. Có thể ghi EC là nguồn core HR cho toàn bộ 500 người không? Vì sao?
2. Lập ma trận nguồn cho hồ sơ G1, hồ sơ G2, nhu cầu tuyển, cost center và kết quả payroll.
3. Vẽ bằng chữ hai đường bàn giao tuyển dụng, không thêm Onboarding vào G1.
4. Đánh giá kết luận về lương tháng 07 của APP-X07 theo đúng dữ kiện.
5. Cần những bằng chứng nào để kết luận PAY-X sẵn sàng tính payroll tháng 08 cho trường hợp này?
6. Nếu PAY-X hiển thị ngày hire 21/07/N, trong khi EC là 01/08/N, cần kiểm tra gì trước khi sửa?
7. Nếu chỉ có một dòng “Recruiting thành công” trong báo cáo tổng, vì sao chưa đủ để nghiệm thu end-to-end?

### 13.2. Phần tự đối chiếu

**Câu 1:** Không. G1 vẫn có nguồn core HR ở SAP HCM; G2 chuyển nguồn sang EC trong phạm vi và từ ngày đã xác định. Tên một suite hoặc số lượng người trong tenant không thay cho phân chia nguồn.

**Câu 2:**

| Dữ liệu | Nguồn theo ca |
|---|---|
| Hồ sơ core HR G1 | SAP HCM |
| Hồ sơ core HR G2 từ mốc chuyển nguồn | EC |
| Requisition/application/offer | Recruiting trong phạm vi được triển khai |
| Danh mục cost center | Finance |
| Kết quả payroll G1 | PAY-H |
| Kết quả payroll G2 | PAY-X |
| Trạng thái cấp thiết bị/quyền | Hệ chuyên trách, không dùng làm bằng chứng kết quả payroll |

Quyền duy trì từng trường payroll đặc thù vẫn cần được ghi rõ hơn khi triển khai; không được suy PAY-X là nguồn của mọi dữ liệu chỉ vì nó tính payroll.

**Câu 3:**

~~~text
G1:
Recruiting
  → giao diện bàn giao đã được doanh nghiệp xác nhận
  → hire tại SAP HCM
  → dữ liệu và xử lý payroll tại PAY-H
  → hậu xử lý theo thiết kế

G2:
Recruiting
  → Onboarding
  → hire tại EC
  → bàn giao dữ liệu theo hợp đồng
  → PAY-X tính payroll
  → trả kết quả / hạch toán / thanh toán theo thiết kế
~~~

Sơ đồ G1 mô tả phạm vi giả định, không khẳng định có một tích hợp tiêu chuẩn duy nhất cho mọi SAP HCM.

**Câu 4:** Kết luận của quản lý chưa được dữ kiện hỗ trợ. Ngày hire là 01/08/N, trong khi tháng đang hỏi là 07/N. Hire hoàn tất sớm, dữ liệu được payroll nhận sớm và cấp laptop không làm thay đổi ngày hiệu lực. Không có dữ kiện tạo nghĩa vụ lương tháng 07 trong ca.

**Câu 5:** Cần đối chiếu đúng người/employment, ngày hire 01/08/N, dữ liệu công việc, thành phần đầu vào payroll, mã danh mục, điều kiện chọn kỳ và phản hồi chấp nhận nghiệp vụ. Đến khi chạy, cần kết quả quan sát đúng tháng 08 và các bước kiểm soát tương ứng. Trạng thái nhận ngày 21/07 chỉ là một phần bằng chứng.

**Câu 6:** Kiểm giá trị tại nguồn, phiên bản dữ liệu đã duyệt, mapping ngày, payload được phép xem, quy tắc xử lý tại PAY-X và log của lần nhận. Ngày 21/07 có thể đã bị lấy nhầm từ ngày truyền/nhận. Nếu nguồn đúng, không sửa ngày hire EC thành ngày nhận để “cho khớp”. Sửa nguyên nhân và kiểm lại theo đúng quyền sở hữu.

**Câu 7:** Một trạng thái Recruiting không chứng minh hire, dữ liệu đích, payroll result, posting hoặc thanh toán. Cần tiêu chí độc lập tại mỗi điểm bàn giao, với khóa liên hệ và thời gian đủ để tái lập.

## 14. Hồ sơ phạm vi cần bàn giao trước cấu hình

Một bộ hồ sơ thực dụng có thể gồm sáu phần sau:

| Phần | Nội dung tối thiểu |
|---|---|
| Bản đồ giải pháp | Tên hệ, sản phẩm/release, population, core HR và payroll tương ứng |
| Ma trận quy trình | Tuyển mới, thay đổi, chuyển, tái tuyển, nghỉ việc; hệ thực hiện từng bước |
| Ma trận dữ liệu | Nguồn theo trường/nhóm dữ liệu, chiều, hiệu lực và quyền sửa |
| Danh mục giao diện | Trigger, mapping, khóa, lịch, lỗi và phản hồi |
| Tiêu chí kiểm chứng | Nguồn, đích, kết quả nghiệp vụ, kế toán và thanh toán trong phạm vi |
| Phân công vận hành | Ai duyệt dữ liệu, theo dõi lỗi, sửa nguồn, sửa tích hợp và kiểm lại |

Mỗi quyết định cần đủ cụ thể để một người cấu hình biết phải tạo quy tắc ở đâu và một người kiểm thử biết phải quan sát kết quả nào. Các mục chưa biết phải được ghi là điểm cần xác nhận, không lấp bằng một giả định ngầm.

Ví dụ một phát biểu có thể triển khai:

> Với nhân viên G2 có ngày hire từ 01/07/N, EC là nguồn Job Information. PAY-X nhận giá trị đã được duyệt cùng các khoảng hiệu lực theo hợp đồng. HR sửa dữ liệu nghiệp vụ tại EC; nhóm tích hợp xử lý lỗi biến đổi hoặc chuyển dữ liệu; payroll xác nhận điều kiện tính và kết quả kỳ.

Phát biểu “đồng bộ toàn bộ dữ liệu nhân sự thời gian thực” chưa đủ vì thiếu tập trường, population, thời gian, trạng thái và trách nhiệm.

## 15. Những kết luận cần tránh khi khảo sát

| Kết luận vội vàng | Cách xác minh phù hợp |
|---|---|
| Đã có SuccessFactors nghĩa là đã dùng EC làm core HR | Xác nhận module, phạm vi dữ liệu và population |
| Candidate đã Hired nghĩa là payroll đã sẵn sàng | Đối chiếu hire và dữ liệu đích cùng điều kiện payroll |
| Onboarding hoàn tất nghĩa là mọi tài sản và quyền đã hoàn tất | Kiểm hệ thực hiện từng nhiệm vụ và bằng chứng bàn giao |
| EC chứa mức lương nên EC đã tính net payroll | Tìm hệ và kết quả tính lương của kỳ |
| Có ECP nghĩa là không cần xác định nguồn core HR | Ghi rõ EC, phạm vi dữ liệu và cấu hình tích hợp phù hợp |
| Person ID, User ID và personnel number luôn giống nhau | Kiểm bảng liên hệ và quy tắc cấp khóa thực tế |
| Ngày truyền là ngày có hiệu lực | Đọc đúng trường nghiệp vụ và các khoảng hiệu lực |
| Hai hệ có cùng số dòng nghĩa là đã đồng nhất | So tập khóa, giá trị và thời gian |
| Payroll result đúng nghĩa là đã hạch toán và chi tiền | Kiểm riêng posting, chứng từ và trạng thái thanh toán |
| Sửa trực tiếp hệ nhận là giải pháp lâu dài | Xác định quyền sở hữu, nguyên nhân và lần truyền tiếp theo |
| Một sơ đồ chuẩn áp dụng cho mọi quốc gia, pháp nhân | Xác nhận hỗ trợ, phạm vi localization và kiến trúc thực tế |

Khi khảo sát hoặc xử lý lỗi, hãy bắt đầu bằng một sự kiện cụ thể: một application, một hire, một thay đổi có hiệu lực hoặc một kỳ payroll. Lần theo người, quan hệ việc làm, dữ liệu đầu vào và kết quả ở từng điểm bàn giao. Cách làm này biến phạm vi giải pháp thành một chuỗi trách nhiệm có thể cấu hình và kiểm chứng.
