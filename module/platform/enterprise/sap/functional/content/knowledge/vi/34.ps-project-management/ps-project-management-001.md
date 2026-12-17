# Thiết lập project profile, project definition, WBS và quan hệ tổ chức theo giải pháp dự án đang dùng

## Mục tiêu và phạm vi

Trong SAP_FUNCTIONAL, cấu trúc dự án phải giúp người thực hiện chọn đúng đối tượng khi ghi giờ, mua dịch vụ, tập hợp chi phí và đối chiếu với tài chính. Một cây WBS đẹp nhưng sai đơn vị tổ chức hoặc sai đối tượng hạch toán vẫn có thể làm báo cáo dự án lệch.

Sau bài này, người học có thể:

- Xác định mô hình dự án đang triển khai trước khi chọn ứng dụng và cách cấu hình.
- Phân biệt project profile, project definition và WBS element.
- Lập bản thiết kế tổ chức và cấu trúc cho PS-07, tách phần tư vấn khỏi triển khai.
- Kiểm tra giá trị mặc định, chỉ báo nghiệp vụ và liên kết chứng từ trước khi cho phép thực hiện.

Bài tập dùng dữ liệu minh họa DV-07. Các thao tác được mô tả để học trên môi trường đào tạo có quyền phù hợp, không phải yêu cầu thay đổi hệ thống thật. Bài này dừng ở thiết lập và kiểm chứng cấu trúc; không hướng dẫn hoàn tất ghi nhận doanh thu, lập hóa đơn hay quyết toán dự án.

## 1. Chọn đúng giải pháp trước khi thiết lập

Cùng có tên “project” nhưng không có nghĩa là dùng cùng đối tượng, màn hình và khả năng tùy chỉnh.

| Giải pháp đã xác nhận trong hệ thống | Cách tiếp cận trong bài |
|---|---|
| SAP Project System cổ điển trên SAP ERP hoặc SAP S/4HANA on-premise/private edition có triển khai PS | Thiết kế project profile, project definition và cây WBS. Đây là nhánh minh họa chính. Phải kiểm tra phiên bản, phạm vi triển khai và quyền trước khi dùng giao dịch |
| Enterprise Projects trên SAP S/4HANA Cloud Public Edition | Dùng mô hình và ứng dụng Enterprise Projects của phạm vi đã kích hoạt; không mặc nhiên áp dụng quyền tùy chỉnh profile như PS cổ điển |
| Customer Projects trong Professional Services trên SAP S/4HANA Cloud Public Edition | Thiết kế theo customer project, work packages và work items; ghi rõ ánh xạ với mã nghiệp vụ DV-07, không xem đó là thao tác tạo WBS thủ công trong PS cổ điển |

SAP phân biệt Enterprise Projects với customer/internal projects của Professional Services. Với Enterprise Projects trong Public Edition, các project profile được cung cấp cho các mục đích khác nhau và không được sửa như profile tùy biến của PS cổ điển. [Nguồn: SAP Learning, Project Profiles và WBS trong Public Edition](https://learning.sap.com/courses/applying-business-processes-in-management-accounting-and-profitability-analysis/describing-project-profiles-wbs-elements-and-financial-planning_d52049e3-0011-4de7-8aba-0e1583fac9d4).

Ở Professional Services, cấu trúc làm việc gồm project, work packages và work items; người quản lý lập kế hoạch gói việc, nguồn lực và thanh toán trong các ứng dụng tương ứng. [Nguồn: SAP Learning, Customer Project Management](https://learning.sap.com/courses/exploring-fundamentals-of-sap-s-4hana-cloud-public-edition-professional-services/introducing-customer-project-management-for-professional-services_b4f0ce60-556a-449c-891f-0ebca1e05b53).

**Phiếu nhận diện cần ghi trước khi làm:** sản phẩm/edition, release, mô hình dự án, ứng dụng được cấp, phạm vi nghiệp vụ, người quản lý cấu hình và cách ghi nhận tài chính đã chọn. Không chỉ ghi “SAP S/4HANA”.

Nếu chỉ có mô hình Professional Services, hãy giữ PS-07, WBS-10 và WBS-20 làm mã tham chiếu nghiệp vụ rồi ghi lại đối tượng thật do giải pháp tạo. Không tạo thêm một dự án PS độc lập để giả vờ rằng hai mô hình tự đồng bộ.

## 2. Ba lớp đối tượng và trách nhiệm của từng lớp

| Lớp | Vai trò | Thiết kế áp dụng cho DV-07 |
|---|---|---|
| Project profile | Bộ tham số xử lý và giá trị mặc định cho một nhóm dự án | Profile cho dự án dịch vụ có theo dõi chi phí và doanh thu, không chọn profile đầu tư chỉ vì có WBS |
| Project definition | Khung quản lý chung của một dự án cụ thể | PS-07, gắn bối cảnh hợp đồng HD-07 của KH-07 và các tham chiếu quản trị |
| WBS element | Phần việc có phạm vi và trách nhiệm xác định trong cây công việc | WBS-10: tư vấn; WBS-20: triển khai |

Trong PS cổ điển, project definition mang dữ liệu khung và mặc định cho WBS mới, bao gồm tham số kế hoạch và tổ chức. Nó không phải đối tượng account assignment để ghi chi phí trực tiếp. WBS biểu diễn phân rã công việc; network và activity phục vụ mô hình hóa tiến trình thực hiện. [Nguồn: SAP Learning, Creating Operative WBS](https://learning.sap.com/courses/carrying-out-the-basic-configuration-of-sap-s-4hana-project-system/creating-operative-work-breakdown-structures-wbs-).

Vì vậy, trong thiết kế bài tập:

- Dòng giờ tư vấn phải dẫn đến WBS-10 thuộc PS-07, không chỉ có mã PS-07 ở phần mô tả.
- Chi phí triển khai phải dẫn đến WBS-20, kể cả khi phần giờ đó chưa được phép tính tiền.
- KH-07 là khách hàng; WBS-10 là phần việc. Không thay thế trường khách hàng bằng mã WBS hoặc ngược lại.
- HD-07 và BG-07 là mã tham chiếu nghiệp vụ. Chỉ ghi là liên kết tích hợp khi đã xác định đúng loại đối tượng và quan hệ trong giải pháp.

Một profile có thể phục vụ nhiều dự án. PS-07 là một dự án cụ thể, không phải profile dùng chung cho mọi hợp đồng của KH-07.

## 3. Thiết kế quan hệ tổ chức

PS sử dụng các đơn vị tổ chức của những phân hệ liên quan thay vì tạo một “company code PS” riêng. Việc phối hợp kế toán, kiểm soát chi phí và logistics phải nằm trong thiết kế tổ chức chung. [Nguồn: SAP Learning, Project Organization Structure](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/creating-project-structures-1).

### 3.1. Bảng ánh xạ bắt buộc làm rõ

Các ký hiệu trong dấu ngoặc nhọn dưới đây là chỗ cần điền từ môi trường đào tạo; chúng không phải mã SAP đã được cung cấp trong DV-07.

| Thuộc tính | Giá trị phải xác định | Kiểm tra theo thiết kế DV-07 |
|---|---|---|
| Controlling area | {KOKRS hợp lệ} | PS-07, WBS-10 và WBS-20 cùng controlling area |
| Company code | {BUKRS của bên cung cấp dịch vụ} | Chọn pháp nhân ghi sổ hợp đồng; không suy từ địa chỉ KH-07 |
| Object/project currency | VND, theo khả năng và quy tắc tiền tệ của hệ thống | Phân biệt tiền tệ đối tượng với tiền tệ company code và controlling area |
| Profit center | {profit center được duyệt} | Nhất quán với đơn vị chịu trách nhiệm kết quả và quy tắc dẫn xuất đã áp dụng |
| Responsible person/đơn vị quản lý | {người và đơn vị phụ trách} | Xác định ai quản lý PS-07 và ai chịu trách nhiệm từng phần việc |
| Responsible cost center, nếu dùng | {cost center hợp lệ} | Không tự hiểu đây là nơi nhận toàn bộ chi phí khi quyết toán |
| Plant, nếu quy trình yêu cầu | {plant phù hợp} | Xác minh quan hệ tổ chức trước khi tích hợp mua hàng, vật tư hoặc activity |
| Calendar và ngày cơ bản | {calendar}, {ngày bắt đầu/kết thúc} | Lịch làm việc phù hợp; chưa có ngày thì chưa tự điền để vượt kiểm tra |

Controlling area của project definition áp dụng cho toàn dự án, không đổi riêng trên một WBS. PS cho phép có các company code, plant hoặc business area khác nhau trên các WBS trong điều kiện hợp lệ; do đó không thể xem mọi trường tổ chức đều bất biến hoặc mọi trường đều được đổi tùy ý. [Nguồn: SAP Help, Organizational Data của PS](https://help.sap.com/docs/SAP_ERP/01032ef9a74b4326998a66f9c408d6d2/e572bb53707db44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

**Lựa chọn của bài tập:** dùng một company code cho cả hai WBS để kiểm thử cấu trúc cơ bản. Đây là lựa chọn thiết kế minh họa, không phải kết luận rằng SAP cấm dự án nhiều company code. Nếu cần nhiều pháp nhân, phải bổ sung thiết kế liên công ty và kiểm thử tích hợp riêng.

### 3.2. Ba quan hệ dễ nhầm

1. **Responsible cost center và đối tượng nhận quyết toán:** một trường cho biết trách nhiệm quản lý không đủ chứng minh có quy tắc chuyển chi phí.
2. **Profit center và cost center:** không dùng hai trường thay thế nhau chỉ để báo cáo không bị trống.
3. **Company code và customer:** company code trả lời bên nào ghi sổ, customer trả lời khách nào trong giao dịch bán hàng.

Với dữ liệu chưa có trong đề, bàn giao bảng cần bổ sung và người xác nhận. Không tự tạo mã tổ chức giả rồi coi đó là dữ liệu chuẩn của hệ thống.

## 4. Chuẩn bị project profile cho nhánh PS cổ điển

Project profile tập hợp các tham số như dữ liệu tổ chức, status, lập lịch, kế hoạch, ngân sách và quyết toán. Cờ Only One Root giới hạn cấu trúc còn một WBS gốc; All Acct Asst Elem ảnh hưởng cách đặt cờ account assignment mặc định. [Nguồn: SAP Learning, Customizing WBS](https://learning.sap.com/courses/carrying-out-the-basic-configuration-of-sap-s-4hana-project-system/customizing-wbs).

### 4.1. Phiếu quyết định cấu hình

Bảng sau là đề xuất thiết kế cho bài tập, không phải danh sách giá trị mặc định áp dụng cho mọi hệ thống.

| Nhóm quyết định | Thiết kế cần thống nhất | Cách chứng minh phù hợp |
|---|---|---|
| Mục đích dự án | Dự án dịch vụ cần theo dõi chi phí thực và doanh thu theo phần việc | Không chọn đối tượng chỉ thống kê nếu mục tiêu là nơi tập hợp chi phí thực |
| Tổ chức mặc định | Dùng bộ giá trị đã duyệt ở mục 3 | Mở lại PS-07 và từng WBS để so với bảng, không chỉ xem profile |
| Trạng thái | Xác định trạng thái cho phép ghi giờ, mua hàng và ghi sổ; quy định riêng cổng nghiệm thu | Có ma trận trạng thái và hành động được phép, không dùng “đã lưu” thay cho “được phép thực hiện” |
| Cấu trúc | Chọn một WBS gốc hoặc cho phép hai WBS cùng cấp cao nhất | Cây lưu lại đúng thiết kế, không tạo WBS-20 làm con của WBS-10 để biểu diễn thứ tự nghiệm thu |
| Lập kế hoạch | Tách 12 giờ tư vấn và 8 giờ triển khai của BG-07 | Không cộng thêm đề nghị 2 giờ chưa duyệt vào baseline 20 giờ |
| Kết quả tài chính | Chi phí ghi theo tháng phát sinh, không vốn hóa trong tình huống này | Không sao chép logic dự án đầu tư mà không xem lại |
| Tích hợp | Chỉ bật/dùng chức năng có trong phạm vi triển khai | Có tài liệu ánh xạ đối tượng ghi giờ, mua hàng và bán hàng |

Trong môi trường cho phép tùy chỉnh, người cấu hình nên dùng bản sao profile phù hợp trong không gian cấu hình dành cho khách hàng, không sửa trực tiếp profile chuẩn chỉ để làm bài. Tên profile minh họa có thể là ZDV07 nếu quy tắc đặt mã tại nơi học cho phép; đó không phải mã chuẩn SAP.

Với PS cổ điển, vị trí cấu hình là Project System → Structures → Operative Structures → Work Breakdown Structure (WBS) → Create Project Profile. Tài liệu SAP mô tả profile là nơi xác định mặc định cho các thuộc tính dự án và đối tượng liên quan. [Nguồn: SAP Help, cấu hình Project Profile](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9c4986bda35f4840ae438960ffbef64d/750b66ea3aaf43dfae1284e7be74e617.html?locale=en-US&q=work+instructions). Nguồn này minh họa một loại dự án sản xuất; không sao chép thiết lập project stock của ví dụ đó sang DV-07.

OPSA là giao dịch duy trì project profile, còn CJ20N là Project Builder trong PS cổ điển. Chúng chỉ là điểm truy cập khi hệ thống và vai trò hỗ trợ. [Nguồn: SAP Help, PS transaction codes](https://help.sap.com/docs/SUPPORT_CONTENT/prosys/3363506264.html).

### 4.2. Không nhầm mặc định với kiểm soát bắt buộc

Trong thiết kế kiểm thử, cần phân loại từng trường:

- Mặc định: hệ thống đề xuất để giảm nhập lại.
- Bắt buộc: người dùng phải nhập trước khi lưu hoặc chuyển bước.
- Dẫn xuất/kiểm tra: giá trị phụ thuộc quy tắc và điều kiện khác.
- Khóa thay đổi: có giới hạn do trạng thái hoặc giao dịch đã phát sinh.

Muốn company code của DV-07 luôn đúng, phải kiểm tra cả tình huống nhập khác mặc định và thông báo hệ thống trả về. Không kết luận rằng trường đó được bảo vệ chỉ vì màn hình ban đầu đã hiện đúng giá trị.

Tương tự, sau khi đổi một thiết lập trên bản sao profile, cần mở lại dự án cũ và tạo đối tượng thử mới để ghi nhận phạm vi tác động. Không giả định mọi dữ liệu đã tạo sẽ tự được cập nhật.

## 5. Tạo project definition và cây WBS

### 5.1. Thiết kế cấu trúc tối thiểu

Cây nghiệp vụ của DV-07:

~~~
PS-07 · Dự án dịch vụ HD-07 cho KH-07
├── WBS-10 · Tư vấn
└── WBS-20 · Triển khai

Cổng nghiệm thu riêng: WBS-20 chỉ được nghiệm thu sau WBS-10.
~~~

Đây là quan hệ phân rã phạm vi. Hai WBS cùng cấp không tự tạo quan hệ trước–sau.

Nếu profile bắt buộc một WBS gốc, đặt một WBS tổng hợp kỹ thuật dưới project definition, rồi đặt WBS-10 và WBS-20 dưới nó. Ghi rõ mã kỹ thuật và mục đích tổng hợp; các chứng từ DV-07 vẫn phải được định tuyến đến hai WBS nghiệp vụ. Nếu không bắt buộc một gốc, có thể dùng hai WBS cùng cấp cao nhất như hình.

Coding mask là quy tắc mã của môi trường, không phải quy tắc được suy ra từ dấu gạch ngang trong đề. Khi dùng chức năng dẫn xuất hierarchy từ mã, phải có mask tương ứng; nếu không, phải xác định hierarchy rõ ràng khi tạo. [Nguồn: SAP Learning, tạo hierarchy WBS](https://learning.sap.com/courses/carrying-out-the-basic-configuration-of-sap-s-4hana-project-system/creating-operative-work-breakdown-structures-wbs-).

Nếu hệ thống không chấp nhận trực tiếp mã WBS-10, lập bảng ánh xạ giữa mã này và mã WBS kỹ thuật được chấp nhận. Giữ nguyên mã nghiệp vụ trong tài liệu đối chiếu; không âm thầm đổi tên chứng từ hoặc phần việc.

### 5.2. Các chỉ báo nghiệp vụ cần hiểu

Trong PS cổ điển:

| Chỉ báo trên WBS | Ý nghĩa trực tiếp |
|---|---|
| Planning element | Phục vụ lập kế hoạch chi phí trên WBS |
| Account assignment element | Cho phép nhận chi phí thực và cam kết theo chức năng tương ứng |
| Billing element | Cần cho WBS nhận doanh thu |

Các cờ này xác định chức năng của WBS; việc thay đổi còn phụ thuộc trạng thái hệ thống. [Nguồn: SAP Help, Basic Data và Operative Indicators](https://help.sap.com/docs/SAP_ERP_SPV/01032ef9a74b4326998a66f9c408d6d2/e272bb53707db44ce10000000a174cb4.html).

**Thiết kế minh họa lựa chọn cho DV-07:** theo dõi trực tiếp chi phí và doanh thu tại cả WBS-10, WBS-20. Trong nhánh PS cổ điển hỗ trợ thiết kế đó, kiểm tra ba cờ tương ứng trên từng WBS. Một cờ phù hợp không thay thế các điều kiện khác như trạng thái, quyền, dữ liệu chủ và cấu hình tích hợp.

Nếu giải pháp tập hợp doanh thu tại billing WBS cấp trên, phải ghi lại thiết kế thay thế và cách phân bổ/đối chiếu về hai phần việc. Không trình bày số doanh thu chi tiết như thể đã hạch toán trực tiếp trên WBS con.

Cờ Billing element không tự làm cho 17 giờ đã duyệt trở thành 17 giờ được nghiệm thu; cũng không tự lập hóa đơn hay xác định thời điểm ghi nhận doanh thu.

### 5.3. Trình tự thực hiện trên sandbox

1. Hoàn tất phiếu nhận diện giải pháp và bảng tổ chức; kiểm tra đủ quyền cấu hình và quyền tạo dữ liệu chủ.
2. Chọn profile phù hợp hoặc chuẩn bị bản sao theo quy trình cấu hình của nơi học.
3. Tạo project definition PS-07, mô tả dự án, tham chiếu HD-07/KH-07, bộ tổ chức, VND và ngày cơ bản đã được xác nhận.
4. Tạo hai WBS theo cấu trúc đã chọn. Ghi rõ phạm vi tư vấn/triển khai, trách nhiệm và mã ánh xạ nếu có.
5. Kiểm tra chỉ báo và dữ liệu tổ chức thực lưu trên từng WBS.
6. Lưu, đóng rồi mở lại dự án. So cây và thuộc tính với thiết kế; lưu bằng chứng kiểm tra.
7. Chỉ chuyển sang trạng thái thực hiện khi người phụ trách đã duyệt cấu trúc và các điều kiện tích hợp được kiểm chứng.

Không nhập ngày kết thúc 30/06 chỉ vì đây là kỳ báo cáo đầu tiên: dự án DV-07 còn phát sinh trong tháng 7. Chọn ngày dự án theo kế hoạch được xác nhận, tách khỏi ngày chốt báo cáo và ngày hạch toán.

## 6. Kiểm chứng cấu trúc bằng chứng từ, không chỉ bằng cây

Thiết lập được coi là sẵn sàng khi có thể trả lời “dòng này đi đâu và vì sao”, không chỉ “dự án lưu được”.

| Chứng từ/dữ kiện DV-07 | Đích nghiệp vụ cần giữ | Kiểm tra cấu trúc |
|---|---|---|
| TS-10 ngày 25/06/2026, 12 giờ tư vấn | PS-07 / WBS-10 | Không gán nhầm WBS-20 chỉ vì cùng khách hàng |
| TS-20 ngày 26/06/2026, 8 giờ triển khai, 5 duyệt và 3 trả về | PS-07 / WBS-20 | Giữ cả phạm vi giờ thực làm và trạng thái phê duyệt; không chuyển 3 giờ sang WBS-10 |
| EX-07 ngày 28/06, chi hộ 600.000 đồng được thu lại | WBS-10 | Phân biệt khoản thu lại với chi phí tự chịu |
| EX-07, chi phí nội bộ 400.000 đồng tự chịu | WBS-20 | Không dùng cùng mã phân loại thanh toán cho hai khoản vì cùng số chứng từ |
| AC-06 ngày 30/06, nghiệm thu 12 giờ và 600.000 đồng chi hộ | WBS-10 | Không nghiệm thu WBS-20 chỉ vì dự án đã ở trạng thái thực hiện |
| TS-20R ngày 04/07 | Cùng WBS-20 và cùng 3 giờ bị trả của TS-20 | Duyệt bổ sung, không tạo thêm giờ thực làm hoặc chi phí |

Chi phí nội bộ trong đề là 400.000 đồng cho mỗi giờ thực làm, kể cả giờ cần sửa hồ sơ. Giá bán là 1.000.000 đồng/giờ nhưng chỉ giờ được duyệt và khách nghiệm thu mới được tính phí. Đây là hai quy tắc khác nhau cần giữ khi định tuyến dữ liệu.

**Cổng nghiệm thu:** WBS-20 chỉ được nghiệm thu sau WBS-10. Thiết kế phải chỉ ra ai kiểm tra cổng này và bằng chứng nào mở cổng. Nếu hệ thống chưa có cơ chế tự chặn phù hợp, dùng bảng kiểm phê duyệt có kiểm soát để mô phỏng, ghi rõ là kiểm soát thủ công. Không tuyên bố rằng số thứ tự WBS, trạng thái Released hoặc một quan hệ ngày tháng tự đảm bảo điều kiện nghiệm thu.

Tương tự, phần ghi nhận doanh thu theo nghiệm thu của DV-07 cần giải pháp tài chính riêng. Nếu học bằng sổ mô phỏng, ghi rõ phương pháp và liên kết chứng từ; không gán kết quả đó cho project profile.

## 7. Bộ kiểm thử trước khi bàn giao

Bộ kiểm thử này là đề xuất cho sandbox hoặc mô phỏng thiết kế. Không cần phát sinh tiền thật hay lập hóa đơn thật.

| Mã thử | Hành động/đối chiếu | Điều kiện đạt |
|---|---|---|
| STR-01 | Mở lại PS-07 sau lưu | Đúng profile, mô tả, tổ chức và đồng tiền đã duyệt |
| STR-02 | Xem cây phân cấp | Hai phần việc tư vấn/triển khai tách biệt; nút tổng hợp nếu có được giải thích |
| ORG-01 | So controlling area của definition và hai WBS | Cùng giá trị hợp lệ; không có thiết kế đổi controlling area riêng cho WBS-20 |
| ORG-02 | Kiểm tra company code/profit center trên từng WBS | Khớp bảng tổ chức thực dùng, kể cả giá trị do hệ thống dẫn xuất |
| IND-01 | So chỉ báo nghiệp vụ với thiết kế hạch toán | WBS nhận chi phí/doanh thu có điều kiện phù hợp; không dựa vào tên gọi “billing” |
| DOC-01 | Dùng các dòng DV-07 tại mục 6 để kiểm tra ánh xạ | Đủ dự án, WBS, chứng từ, dòng và trạng thái; không chỉ tổng tiền |
| GATE-01 | Giả lập nghiệm thu WBS-20 trước WBS-10 | Bị ngăn theo kiểm soát đã chọn, hoặc bảng kiểm từ chối phê duyệt và nêu rõ đây là mô phỏng |
| COPY-01 | Kiểm tra dự án tạo từ mẫu/bản sao | Không mang nhầm tổ chức, khách, trạng thái hay dữ liệu tham chiếu từ dự án khác |

Với thử lỗi tổ chức hoặc chỉ báo, dùng bản sao thử và ghi kết quả mong đợi theo thiết kế đã phê duyệt. Nếu hệ thống chấp nhận một giá trị mà quy trình bài tập không cho phép, phải ghi nhận lỗ hổng kiểm soát; không tự báo PASS vì “SAP cho lưu”.

**Bằng chứng tối thiểu:** sản phẩm/release, mã dự án và WBS kỹ thuật, bảng ánh xạ mã nghiệp vụ, thuộc tính thực lưu, trạng thái, dữ liệu đầu vào thử, kết quả mong đợi, kết quả quan sát và người xác nhận. Trên mô phỏng giấy, tách rõ cột “thiết kế mong đợi” khỏi “kết quả hệ thống chưa kiểm chứng”.

## 8. Bài thực hành DV-07

### Đề bài

Dùng một bản thiết kế hoặc bản sao đào tạo, không cộng các giao dịch thử vào số liệu dự án thật của tình huống:

- Hợp đồng HD-07 của KH-07, VND, bỏ qua thuế.
- PS-07 có WBS-10 tư vấn và WBS-20 triển khai.
- BG-07 dự kiến 20 giờ; TS-10 có 12 giờ, TS-20 có 8 giờ. Trong TS-20 có 3 giờ bị trả về vì thiếu biên bản.
- Chi phí mỗi giờ thực làm là 400.000 đồng. EX-07 có chi hộ WBS-10 là 600.000 đồng và chi phí tự chịu WBS-20 là 400.000 đồng.
- AC-06 ngày 30/06/2026 chỉ nghiệm thu WBS-10 và khoản chi hộ. WBS-20 được hoãn; chỉ được nghiệm thu sau WBS-10.
- Các mã tổ chức và ngày cơ bản chưa có trong đề phải lấy từ bộ dữ liệu đào tạo được cấp, hoặc ghi là điều kiện còn thiếu.

Yêu cầu:

1. Xác định giải pháp đang dùng và giải thích vì sao không thể mặc định dùng OPSA cho mọi edition.
2. Lập bảng tổ chức, profile và cấu trúc; quyết định cách xử lý trường hợp Only One Root được bật.
3. Chỉ ra đối tượng nhận giờ/chi phí cho từng dòng TS-10, TS-20 và EX-07.
4. Đề xuất kiểm soát điều kiện nghiệm thu WBS-20; phân biệt khả năng chuẩn đã kiểm chứng với phần mô phỏng.
5. Tính chi phí cần phân về hai WBS để phát hiện gán nhầm trước khi triển khai phần báo cáo.

Hãy làm xong thiết kế trước khi đọc phần tự đối chiếu.

### Tự đối chiếu

- Nhánh PS cổ điển: project definition là PS-07; đối tượng chi tiết nhận chi phí là các WBS theo thiết kế, không phải project definition.
- Nếu chỉ cho phép một WBS gốc, thêm lớp tổng hợp phù hợp mà không trộn hai phạm vi nghiệp vụ. WBS-20 không trở thành con WBS-10 chỉ để thể hiện điều kiện nghiệm thu.
- TS-10 về WBS-10, toàn bộ 8 giờ TS-20 về WBS-20. Ba giờ bị trả vẫn là giờ thực làm trong tình huống này.
- Chi phí WBS-10 = 12 × 400.000 + 600.000 = **5.400.000 đồng**.
- Chi phí WBS-20 = 8 × 400.000 + 400.000 = **3.600.000 đồng**.
- Tổng = **9.000.000 đồng**. Đếm thiếu 3 giờ bị trả làm thiếu 1.200.000 đồng chi phí. Duyệt bổ sung TS-20R không tạo thêm khoản 1.200.000 đồng.
- Cổng nghiệm thu phải có kiểm soát riêng. Profile, hierarchy và cờ billing không tự chứng minh khách đã nghiệm thu.
- Chỉ có bảng mô phỏng thì kết luận “thiết kế đã đối chiếu”, không kết luận “hệ thống đã chặn” hoặc “đã ghi sổ thành công”.

## 9. Lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Nơi cần kiểm tra đầu tiên |
|---|---|
| Không tìm thấy OPSA/CJ20N | Edition, mô hình dự án, ứng dụng được cấp và quyền; không suy ra ngay là hệ thống lỗi |
| Lưu được dự án nhưng không chọn được đối tượng cho chứng từ | Mã WBS thực, chỉ báo, trạng thái, quyền và điều kiện tích hợp của chứng từ |
| Báo cáo PS-07 có tổng đúng nhưng sai phần tư vấn/triển khai | Ánh xạ từng dòng WBS và việc nhập vào nút tổng hợp |
| Chi phí bị ghi cả trên cost center và WBS ngoài dự kiến | Thiết kế đối tượng thực/thống kê và cách tích hợp nghiệp vụ, không chỉ nhãn màn hình |
| Dữ liệu tổ chức sau sao chép không đúng | Thuộc tính thực lưu và dữ liệu mẫu; không chỉ giá trị profile hiện tại |
| Doanh thu phát sinh ngay khi “release” dự án trong sổ học | Quy tắc mô phỏng đã nhầm trạng thái kỹ thuật với nghiệm thu thương mại |
| Đổi responsible cost center nhưng nơi nhận quyết toán không đổi | Quy tắc nhận chi phí phải được thiết kế/kiểm tra độc lập với trách nhiệm quản lý |

## Kết luận

Thiết lập tốt bắt đầu bằng việc gọi đúng tên giải pháp, sau đó mới chọn profile và tạo dự án. Với DV-07, cấu trúc phải giữ riêng WBS-10 và WBS-20, tổ chức phải hợp lệ, từng dòng nghiệp vụ phải có đích rõ ràng. Chỉ khi kiểm tra lại thuộc tính thực lưu và đường đi của dữ liệu, cấu trúc PS-07 mới đủ cơ sở cho các bài kế hoạch, mua hàng, ghi giờ và đối chiếu tài chính tiếp theo.
