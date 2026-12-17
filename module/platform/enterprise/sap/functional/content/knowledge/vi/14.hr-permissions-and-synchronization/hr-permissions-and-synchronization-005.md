# Kiểm tra mốc hiệu lực và thứ tự đồng bộ tổ chức trước hồ sơ nhân viên hoặc dữ liệu trả lương

## 1. Mục tiêu và phạm vi

Một quyết định điều chuyển có thể đã đúng ở HR nhưng payroll vẫn dùng trung tâm chi phí cũ. Nguyên nhân có thể là cost center mới chưa tồn tại ở hệ nhận, khoảng hiệu lực bị cắt sai, dữ liệu mới nằm trong staging chưa được áp dụng, hoặc giao diện chỉ chọn một ảnh hiện tại và bỏ mất lịch sử. Trạng thái “đã gửi” không đủ để phân biệt các tình huống này.

Bài thuộc chương **Quyền và đồng bộ HR** của SAP Functional. Mục tiêu là kiểm chứng dữ liệu tổ chức, hồ sơ nhân viên và dữ liệu trả lương được sử dụng đúng quan hệ phụ thuộc, đúng ngày và đúng phạm vi. Người học cần:

- Xác định nguồn có thẩm quyền và chiều truyền của từng nhóm dữ liệu.
- Lập quan hệ phụ thuộc giữa danh mục, phân công nhân viên và dữ liệu payroll.
- Phân biệt ngày duyệt, ngày hiệu lực, timestamp thay đổi, ngày truyền, kỳ lương và ngày ghi sổ.
- Kiểm tra dữ liệu đã được áp dụng ở đích, gồm cả khoảng quá khứ và tương lai cần thiết.
- Xử lý dữ liệu đến trước phụ thuộc, gửi bù và gửi lại mà không nhân bản hồ sơ.
- Đặt điều kiện chặn/bỏ chặn nghiệp vụ có bằng chứng.
- Truy hệ quả đến công, cost center và chi phí để xác nhận toàn chuỗi.

Ca chính là **HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm**, mã ngữ cảnh **nhan-su-tien-luong**. Công ty NS01, giờ Việt Nam, tiền VND. Lịch, mức tiền và bút toán chỉ dùng kiểm thử; bỏ qua thuế, bảo hiểm và các khoản ngoài đề. Không dùng hồ sơ, tài khoản hoặc thông tin ngân hàng thật.

Các giá trị tính trong bài là kết quả mong đợi. Chưa có thao tác SAP nào được thực hiện thay người học. Kết quả quan sát phải được ghi riêng khi dùng môi trường, đúng tài khoản và quyền được giao.

## 2. Thứ tự đồng bộ bắt đầu từ quan hệ phụ thuộc

### 2.1. Phân biệt dữ liệu tổ chức và quan hệ phân công

| Nhóm | Ví dụ | Điều cần kiểm |
|---|---|---|
| Đối tượng/danh mục | Pháp nhân, đơn vị, job, position, cost center | Khóa, trạng thái, phạm vi và hiệu lực |
| Quan hệ tổ chức | Position thuộc đơn vị, quan hệ quản lý | Hai đầu quan hệ và ngày áp dụng |
| Người và employment | Định danh, hire, quan hệ việc làm | Đúng người/kịch bản và không trùng |
| Phân công theo ngày | Đơn vị, cost center, quản lý của người | Tham chiếu hợp lệ tại ngày cần dùng |
| Dữ liệu thời gian/thù lao | Công, nghỉ, overtime, khoản một lần | Đúng người, ngày gốc, loại và phê duyệt |
| Kết quả payroll/hạch toán | Kết quả kỳ, chi phí, nghĩa vụ | Đầu vào đầy đủ và trách nhiệm đúng |

Cost center master là một đối tượng; việc NV-07 được gán CC-B từ 16/07 là một quan hệ khác. Đồng bộ thành công cost center không tự chuyển nhân viên. Đồng bộ hồ sơ nhân viên cũng không tự chứng minh danh mục đã có đủ tại mọi hệ sử dụng.

Trong một kịch bản SAP mô tả, Financials là nguồn cost center, còn EC quản lý assignment của nhân viên vào cost center. Tài liệu nêu việc sao chép nhân viên phụ thuộc phân phối cost center đúng. Đây là phạm vi của kịch bản đó, không phải quy tắc đặt EC làm nguồn mọi dữ liệu tài chính. [SAP Help — Integration Scenario for Cost Centers](https://help.sap.com/doc/d6f4318b83de4b06bcc53e92cb50c42a/2605/en-US/SF_S4_EC_CC_HCI_en-US.pdf#page=13)

### 2.2. Mô hình phụ thuộc dễ kiểm chứng

~~~text
Danh mục và mã tham chiếu cần dùng đã hợp lệ tại đích
    → người/employment được nhận diện đúng
    → phân công và các quan hệ được áp dụng đúng ngày
    → công/thù lao có thể gắn đúng người và trách nhiệm
    → payroll được phép dùng tập đầu vào đã sẵn sàng
    → hạch toán chi phí đúng đối tượng
~~~

Mũi tên thể hiện điều kiện nghiệp vụ phải được thỏa mãn trước khi **sử dụng** dữ liệu phụ thuộc. Nó không khẳng định mọi bản tin mạng bắt buộc phải đến theo một chuỗi cứng.

Một giải pháp có staging có thể nhận nhân viên trước, giữ yêu cầu chờ danh mục rồi áp dụng sau. Giải pháp khác có thể từ chối và cần gửi bù. Cả hai phải chứng minh dữ liệu chưa đủ điều kiện không lọt vào bước chốt lương với cost center sai.

### 2.3. Kiểm đúng phụ thuộc, không chờ toàn bộ tổ chức

Không cần chặn toàn bộ nhân viên chỉ vì một cost center không liên quan còn lỗi. Với mỗi đối tượng, xác định đúng các phụ thuộc cần cho giao dịch và kỳ đang xét.

Ví dụ một nhân viên không dùng CC-B không nhất thiết phải đợi MAP-07 của NV-07. Tuy nhiên người vận hành không được tự bỏ NV-07 khỏi báo cáo rồi kết luận toàn bộ đợt đã hoàn tất. Báo cáo phải có tập đủ điều kiện, tập lỗi và quyết định chặn rõ ràng.

Nếu một quan hệ quản lý phụ thuộc vào một người cũng đang được tạo, cần đọc cơ chế chờ/xử lý của giải pháp. Không tạo một nhân viên quản lý giả để làm hết lỗi, cũng không tự bỏ quan hệ bắt buộc.

### 2.4. Chỉ một nguồn quyết định mỗi quan hệ trong cùng phạm vi

SAP cho phép tạo một số quan hệ position bằng organizational assignment replication hoặc organizational object replication trong phương án tương ứng. Hai cách có thể bổ sung nhau nhưng không được đồng thời tạo trùng cùng quan hệ. [SAP Help — Choosing Replication for Position Relationships](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/deciding-between-organizational-assignment-replication-and-organizational-object-replication-from-employee-central-to-create-position-relationships-in-sap-s-4hana)

Khi khảo sát, ghi riêng quan hệ nào lấy từ Job Information, quan hệ nào lấy từ Position Management hoặc nguồn khác được hỗ trợ. Không vẽ hai mũi tên tạo cùng dữ liệu rồi trông chờ hệ tự hiểu cái nào thắng.

HR-07 không cung cấp position hay cây quan hệ tổ chức. Bài không thêm các mã đó vào ca. Phần position chỉ giúp nhận diện quyết định phạm vi nếu môi trường thực hành có triển khai.

## 3. Xác nhận kiến trúc trước khi chọn trình tự và công cụ

### 3.1. Hồ sơ giải pháp tối thiểu

| Nội dung | Phải ghi |
|---|---|
| Core HR | EC, SAP HCM hoặc HRIS nào là nguồn cho population này |
| Payroll | ECP, payroll SAP HCM hoặc nhà cung cấp nào |
| Financials | Nơi duy trì danh mục/ghi nhận chi phí trong luồng |
| Sản phẩm và release | Gồm add-on tích hợp nếu sử dụng |
| Luồng danh mục | Nguồn, đích, công nghệ và chủ sở hữu |
| Luồng nhân viên | Phương án, trường, đối tượng và lịch sử được truyền |
| Luồng thời gian/pay | Điều kiện chọn, phê duyệt, kỳ và phản hồi |
| Kênh theo dõi | Monitor, log, staging hoặc công cụ xác nhận phù hợp |
| Quyền | Người đọc log, sửa nguồn, sửa mapping và xử lý lại |

Không suy từ tên “SAP” rằng mọi nhóm dữ liệu cùng client hoặc cùng ngày cập nhật. Payroll có thể có danh mục cost center riêng cần được cấp từ luồng khác.

### 3.2. PA_SE_IN và ECS4HCM có cách staging khác nhau

Tài liệu PA_SE_IN mô tả staging riêng cho employee organizational assignments, giúp tách việc nhận yêu cầu khỏi áp dụng quan hệ. [SAP Help — Staging Area for Organizational Assignment Replication](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL_INTEGRATION_TO_SAP_BUSINESS_SUITE/a7f164924edd4dfe817b7bdc2fc4927a/910ab162875646d6bf06228ac8cb4c3b.html)

Với ECS4HCM, SAP giới thiệu staging cho employee data bao gồm organizational assignments. Việc nhận dữ liệu được tách khỏi cập nhật infotype; công cụ xem và xử lý là nhóm chức năng của staging mới. [SAP Help — New Staging Area for Employee Data](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/upgrading-from-pa-se-in-to-ecs4hcm-for-data-replication-from-employee-central/new-staging-area-for-employee-data)

SAP đồng thời nêu staging riêng cho organizational assignments và một số chương trình cũ không còn dùng trong ECS4HCM. Vì vậy, không hướng dẫn người học chạy một chương trình PA_SE_IN chỉ vì một bài trên mạng dùng nó. [SAP Help — Separate Organizational Assignment Staging Removed](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/upgrading-from-pa-se-in-to-ecs4hcm-for-data-replication-from-employee-central/staging-area-for-organizational-assignment-replication-no-longer-available?locale=en-US&state=PRODUCTION&version=2605)

Trong bài thực hành, chọn đúng monitor/viewer được triển khai và ghi tên đó trong bằng chứng. Không sửa các bảng staging trực tiếp hoặc xóa yêu cầu để làm màn hình hết lỗi.

### 3.3. Cost center có thể đi qua MDI hoặc luồng khác

SAP có kịch bản cost center từ S/4HANA Financials qua SAP Master Data Integration đến EC. Kịch bản này có yêu cầu về data model, distribution model và cấu hình inbound; phải kiểm đúng tài liệu của giải pháp được dùng. [SAP Help — Cost Center from MDI to Employee Central](https://help.sap.com/docs/intelligent-enterprise/mdi-cross-product-guide/scenario-integrating-cost-center-from-sap-master-data-integration-to-employee-central)

Tài liệu về luồng cost center cũ cũng nêu lưu ý chuyển đổi theo phiên bản và hướng dùng MDI cho tích hợp mới. Không lấy một bài hướng dẫn IDoc/Cloud Integration cũ làm mặc định cho mọi triển khai S/4HANA hiện hành. [SAP Help — Introduction to Cost Center Replication](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL_PAYROLL/185f14fbe60d4bbb8d7d5e4f8d89b24b/d35477ccc3c64263a3c61ce2b820b3a6.html)

HR-07 chỉ nói hệ đích chưa có CC-B; không chỉ định MDI, IDoc hoặc add-on. Vì vậy bài giữ trình tự nghiệp vụ trung lập: xác minh danh mục ở nguồn, truyền đúng luồng được giao, kiểm đã áp dụng ở đích, rồi xử lý lại DC-07.

### 3.4. Monitor phải có đúng target và loại nội dung

Data Replication Monitor trong EC nhận thông báo/xác nhận từ các tích hợp tương ứng. Muốn dùng để kết luận phải kiểm cấu hình target, loại nội dung, quyền truy cập và thông tin phản hồi. [SAP Help — Setting Up Employee Central Data Replication Monitor](https://help.sap.com/docs/successfactors-employee-central/using-data-replication-monitor/setting-up-employee-central-data-replication-monitor)

Một dòng success của target A không chứng minh target payroll B đã nhận. Dòng cập nhật employee không tự chứng minh time data đã nhận; bản tin truy vấn thành công không luôn đồng nghĩa cập nhật nghiệp vụ đã xong.

Khi chưa có monitor tích hợp tiêu chuẩn cho một nhà cung cấp, dùng log và biên bản xác nhận của giao diện đó. Không tuyên bố monitor EC theo dõi mọi luồng tùy chỉnh.

## 4. Mốc hiệu lực là dữ liệu nghiệp vụ

### 4.1. Tách các loại thời điểm

| Thời điểm | Ý nghĩa | Ví dụ HR-07 |
|---|---|---|
| Ngày quyết định được duyệt | Cho phép thực hiện theo nội dung đã duyệt | DC-07 duyệt 13/07 |
| Ngày/giờ hiệu lực | Khi phân công mới áp dụng | 00:00 ngày 16/07 |
| Timestamp sửa dữ liệu | Khi nguồn ghi nhận thay đổi | Đọc từ log, đề chưa cho |
| Thời điểm trích xuất/gửi | Khi job lấy hoặc chuyển dữ liệu | Đọc từ lần chạy thực tế |
| Thời điểm nhận/áp dụng | Khi đích tiếp nhận và ghi nghiệp vụ | Có thể hai mốc khác nhau |
| Mốc khóa công | Cắt đầu vào đã duyệt của lần đầu | 18:00 ngày 31/07 |
| Ngày công gốc của hồi tố | Quyết định trách nhiệm lịch sử | OT-07 ngày 14/07 |
| Kỳ/ngày ghi bổ sung | Khi chi phí bổ sung được ghi trong ca | Tháng 8, JL-RET-07 ngày 06/08 |

Không đổi ngày hiệu lực thành ngày gửi bù. Một DC-07 được gửi lại sau khi CC-B đã có vẫn phải giữ B từ 16/07 theo quyết định.

### 4.2. Hai khoảng ngày phải liên tục

Dữ kiện HR-07:

~~~text
A: 01/07/2026 đến hết 15/07/2026
B: 16/07/2026 đến hết 31/08/2026
~~~

Nếu giao diện dùng khoảng đóng theo ngày, đây là hai khoảng liền nhau. Nếu kỹ thuật dùng đầu cuối loại trừ, cần biểu diễn tương đương; không tự cộng trừ một ngày trên mọi field.

Các lỗi cần thử:

- A kết thúc 14/07, tạo hở 15/07.
- A kết thúc 16/07 trong khi B bắt đầu 16/07, tạo chồng.
- B bắt đầu 13/07 do lấy ngày duyệt.
- B bắt đầu ngày nhận dữ liệu do mất effective date.
- Chỉ truyền ảnh B hiện tại, làm mất A cần cho công 14/07.

Những lỗi là nhánh minh họa độc lập trên bản sao, không thay dữ kiện ca chính.

### 4.3. Kiểm hiệu lực của đối tượng tham chiếu

Có mã CC-B ở đích chưa đủ. Nó phải được dùng hợp lệ tại những ngày mà phân công/công/payroll cần tham chiếu.

| Phép kiểm | Nội dung |
|---|---|
| Khóa | Mã nguồn có map đúng đối tượng đích không? |
| Phạm vi | Company/controlling area hoặc ngữ cảnh tổ chức có đúng không? |
| Hiệu lực | Có bản ghi bao phủ ngày cần dùng không? |
| Trạng thái | Có active/được phép dùng theo cơ chế của giải pháp không? |
| Phụ thuộc | Pháp nhân hoặc quan hệ bắt buộc của danh mục đã có chưa? |
| Khóa/giới hạn hạch toán | Có điều kiện chặn sử dụng mà cần giải thích không? |

Đề không cung cấp ngày tạo hay validity đầy đủ của master CC-B. Khi thực hành, phải đọc và chứng minh nó hỗ trợ khoảng cần dùng; không tự ghi “CC-B đã hợp lệ từ 01/01” như một dữ kiện đã cho.

Một cost center hết hiệu lực hiện tại vẫn có thể cần được tham chiếu cho ngày lịch sử trong hồi tố, theo khả năng và quy trình hệ thống. Không thay bằng cost center hiện tại chỉ để hết lỗi.

### 4.4. Ngày nghiệp vụ và timestamp không đổi cùng một cách

CompoundEmployee API xử lý tham số last_modified_on với timezone và trả timestamp UTC; các bộ lọc effective date có ý nghĩa khác. Không áp chuyển đổi timestamp mù quáng lên một trường chỉ biểu diễn ngày nghiệp vụ. [SAP Help — Date/Time Handling](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/5bb9a5b997a843c88e769a105e4af4d4/2f1f6265b3bb490e9e85e4f460a4ec9b.html)

Ví dụ chỉ để đọc log: **00:00 ngày 16/07/2026 giờ Việt Nam** tương ứng **17:00 ngày 15/07/2026 UTC**. Một log ở UTC ngày 15/07 có thể vẫn là đúng mốc hiệu lực 16/07 theo giờ ca. Điều đó không cho phép sửa effective date thành 15/07 trong hồ sơ.

Khi điều tra, giữ cả giá trị gốc, timezone và giá trị quy đổi. Nếu trường không chứa timezone, cần đọc định nghĩa của field/API trước khi suy ý nghĩa.

## 5. Khóa và mapping của danh mục

### 5.1. Không dùng tên mô tả làm khóa

Hai cost center cùng tên “Đơn vị B” có thể thuộc ngữ cảnh khác. Cùng một mã ngắn trong hai hệ cũng có thể cần mapping để tránh trùng giữa các nguồn.

Bảng cần lập:

| Dữ liệu | Khóa nguồn | Ngữ cảnh nguồn | Khóa đích | Hiệu lực | Nguồn có thẩm quyền |
|---|---|---|---|---|---|
| Đơn vị | Theo môi trường | Hệ/pháp nhân | Theo mapping | Theo nguồn | Đã xác nhận |
| CC-A | Theo môi trường | Phạm vi tài chính | Theo mapping | Kiểm thực tế | Đã xác nhận |
| CC-B | Theo môi trường | Phạm vi tài chính | Theo mapping | Kiểm thực tế | Đã xác nhận |
| Người quản lý | Khóa người nguồn | Employment liên quan | Khóa người đích | Theo quan hệ | Đã xác nhận |
| NV-07 | Khóa người/việc làm | NS01 | Khóa đích | Từ hire | Đã xác nhận |

CC-A/B là mã giả định của ca. Không suy chúng bằng một externalCode, object ID hoặc PERNR cụ thể trong sản phẩm nếu chưa đọc môi trường.

### 5.2. Danh mục tồn tại và mapping đúng là hai kiểm tra

| Trường hợp | Kết quả |
|---|---|
| CC-B có ở nguồn nhưng chưa có ở đích | Thiếu phân phối/áp dụng danh mục |
| CC-B có ở đích nhưng assignment truyền label | Sai khóa hoặc mapping |
| CC-B có nhưng khác ngữ cảnh công ty | Không được coi là đúng chỉ vì cùng tên |
| CC-B có nhưng từ ngày sau 16/07 | Thiếu bao phủ hiệu lực |
| CC-B đúng, DC-07 vẫn không nhận | Kiểm employee key, quan hệ, field hoặc trạng thái khác |
| DC-07 đúng, time data không nhận | Kiểm điều kiện riêng của luồng thời gian/payroll |

Không viết một nguyên nhân chung “lỗi đồng bộ” cho tất cả. Cần chỉ rõ sai ở nguồn, chọn dữ liệu, mapping, truyền, staging, áp dụng hay sử dụng trong quy trình tiếp.

### 5.3. Giữ nguồn có thẩm quyền khi sửa

Nếu danh mục CC-B do một hệ nguồn quản lý, sửa đúng tại nguồn hoặc đường tạo được duyệt rồi truyền lại. Không tạo một CC-B cục bộ có thuộc tính khác để tạm lấp lỗi mà không có thiết kế đồng nhất.

Nếu nguồn đúng nhưng mapping sai, sửa mapping theo phạm vi được phê duyệt. Không đổi mã của DC-07 sang CC-A để làm đích chấp nhận; đó là sửa dữ kiện nghiệp vụ đúng thành sai.

Sau sửa, phải kiểm lần đồng bộ tiếp theo không ghi đè hoặc tạo bản thứ hai. Chỉ một ảnh “CC-B đã có” ngay sau can thiệp chưa chứng minh luồng vận hành ổn định.


## 6. Initial load, delta và phạm vi lịch sử

### 6.1. Initial load không phải toàn bộ lịch sử vô điều kiện

Một lần initial load chỉ đầy đủ theo population, đối tượng, trường, thời gian và bộ lọc đã chọn. Nếu thiết kế chỉ lấy trạng thái hôm nay, kết quả có thể thiếu các khoảng cần cho hồi tố.

Trước nạp ban đầu, ghi:

- Danh mục và quan hệ nào cần có.
- Nhóm nhân viên nào chuyển nguồn.
- Mốc lịch sử sớm nhất mà quy trình nhận cần sử dụng.
- Dữ liệu hiện tại và tương lai cần giữ.
- Những dữ liệu đã có tại đích từ trước và chủ sở hữu của chúng.
- Phương pháp đối chiếu tập khóa, khoảng ngày và trường quan trọng.
- Cách bắt các thay đổi phát sinh sau lúc trích dữ liệu ban đầu.

Không gọi đợt nạp hoàn tất chỉ vì số người bằng nhau. Một người thiếu có thể bị bù bằng người trùng; một người có thể đúng khóa nhưng thiếu A trước ngày 16/07.

### 6.2. Full Transmission Start Date

FTSD trong các tích hợp SAP tương ứng xác định phạm vi thời gian bắt đầu truyền/xử lý. Nó không phải ngày duyệt DC-07 hoặc timestamp lần job cuối.

Tài liệu ECS4HCM mô tả FTSD cho template group và các mức lựa chọn theo quốc gia hoặc assignment. Khi thay đổi FTSD sau khi đã truyền, có các bước full load/kiểm đồng bộ riêng theo hướng thay đổi. [SAP Help — Deciding on the FTSD for Data Replication](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EC_S4_HCM_INTEGRATION/ff6b495d894a4685accf7e4bfa75da1b/4f679a1ade4541a08f01689c6538d866.html)

Ví dụ assignment-specific FTSD có thể quyết định từ ngày nào bản ghi đích được cập nhật; các bản ghi có hiệu lực kết thúc trước mốc được xử lý theo quy tắc của phương án. Không coi tăng FTSD là cách xóa lỗi lịch sử. [SAP Help — Full Transmission Start Date for Assignment](https://help.sap.com/docs/successfactors-ec-s4-hcm-integration/implementing-data-replication-from-employee-central/full-transmission-start-date-for-assignment?locale=en-US&q=ECPAO_EE_VIEWER)

Với HR-07, bài không tự đặt FTSD. Cần chứng minh môi trường giữ được khoảng A dùng cho 14/07 và khoảng B từ 16/07. Nếu cấu hình hoặc quá trình chuyển nguồn khiến phần A chỉ được lưu tại hệ cũ, hồ sơ đối chiếu phải chỉ rõ nguồn lịch sử và cách payroll dùng nó; không tuyên bố có đủ lịch sử chỉ từ ảnh B.

### 6.3. Bẫy chọn mốc quá muộn

Một nhánh minh họa riêng: người triển khai chọn phạm vi tải chỉ từ 16/07 nhưng cần tính công tháng 7 đầy đủ và hồi tố 14/07. Nếu không có dữ liệu lịch sử hợp lệ khác ở đích, phạm vi đó không đáp ứng quy trình của bài.

Hướng xử lý cần là quyết định lại phạm vi lịch sử và nạp/đối chiếu theo cơ chế hỗ trợ. Không:

- Đổi ngày công OT-07 từ 14/07 thành 16/07.
- Gán khoản đó cho B vì chỉ còn dữ liệu B.
- Sửa thủ công dòng đích mà không có nguồn có thẩm quyền.
- Reset trạng thái hoặc xóa bảng query để thử ngẫu nhiên.

FTSD và chuyển đổi hệ thống là quyết định thiết kế; phải được xử lý có kế hoạch và kiểm tác động. Bài không hướng dẫn thao tác thay FTSD trên hệ thật.

### 6.4. Delta cần xét cả thay đổi và hiệu lực

Một bản ghi có thể đã được nhập từ trước nhưng chỉ đến hôm nay mới có hiệu lực. Nếu luồng chỉ hỏi “có sửa hôm nay không?” mà không theo mô hình đúng, nó có thể bỏ mất thay đổi tương lai khi đến ngày dùng.

CompoundEmployee phân biệt effective-dated delta với period-based delta. Period-based delta chọn dữ liệu phù hợp kỳ đánh giá và những thay đổi hồi tố liên quan; thay đổi tương lai ngoài kỳ có thể chưa được trả về cho kỳ đó. [SAP Help — Period-Based Delta Transmission](https://help.sap.com/docs/successfactors-employee-central/employee-central-compound-employee-api/period-based-delta-transmission-with-compoundemployee-api?locale=en-US)

Nếu dùng effective-dated delta, hệ nhận phải hiểu các time slice quá khứ/tương lai của dữ liệu trả về. Nếu dùng snapshot hoặc giao diện khác, phải có thiết kế tương đương cho ngày hiệu lực và hồi tố. Không áp cơ chế của CompoundEmployee cho mọi API.

### 6.5. Watermark và token không thay thế danh sách lỗi

Một giao diện có thể lưu timestamp/token để lấy phần thay đổi tiếp theo. Cần phân biệt **mốc đã đọc nguồn** với **tập bản ghi đã áp dụng thành công ở đích**.

Ví dụ DC-07 đã được trích trong một đợt nhưng đích từ chối vì CC-B chưa có. Nếu lần sau chỉ đọc thay đổi mới, DC-07 có thể không tự xuất hiện lại. Thiết kế phải có yêu cầu chờ/gửi bù hoặc cơ chế reprocessing của giải pháp.

Không tự sửa watermark tiêu chuẩn để bắt lại một người nếu chưa biết tác động toàn đợt. Người vận hành cần dùng công cụ reprocess/full load có phạm vi được hỗ trợ và có phê duyệt cần thiết của môi trường.

Các kiểm tra kỹ thuật cần đặt ra cho luồng được triển khai:

| Vấn đề | Cần chứng minh |
|---|---|
| Phân trang | Không bỏ trang hoặc xử lý lại thành tác động lặp |
| Timestamp cùng nhau | Ranh giới chọn không bỏ bản ghi theo ngữ nghĩa API |
| Retry | Có liên hệ kết quả đã nhận/đã áp dụng |
| Lỗi từng bản ghi | Không bị mất khỏi danh sách chỉ vì đợt đọc nguồn hoàn tất |
| Token/checkpoint | Được quản lý theo giao diện chuẩn hoặc cơ chế đã thiết kế |
| Nạp lại phạm vi | Không ghi đè sai dữ liệu ngoài quyền nguồn |
| Xóa/vô hiệu hóa | Có quy tắc riêng, không suy việc không thấy trong một trang là đã xóa |

Đây là tiêu chí kiểm, không phải mã để tự xây lại chức năng đồng bộ chuẩn SAP.

## 7. Lịch chạy và điều kiện chuyển bước

### 7.1. Lập danh mục phụ thuộc theo luồng

Một mẫu khảo sát:

| Luồng logic | Đầu vào cần sẵn sàng | Bằng chứng hoàn tất | Bên sử dụng |
|---|---|---|---|
| Danh mục tổ chức | Phê duyệt/nguồn master và quan hệ bắt buộc | Đối tượng đúng khóa/hiệu lực ở đích | Phân công nhân viên |
| Cost center | Ngữ cảnh tài chính, mapping | Đúng mã, hiệu lực, trạng thái dùng | Assignment và chi phí |
| Người/employment | Định danh và sự kiện đã duyệt | Hồ sơ đúng người, không trùng | Assignment/time/pay |
| Phân công | Danh mục và người được tham chiếu | Khoảng ngày/quan hệ đã áp dụng | Công/payroll/quyền |
| Công/thù lao | Người, ngày, loại và phê duyệt | Đầu vào đích hợp lệ, không lặp | Payroll |
| Payroll/hạch toán | Tập đầu vào đủ điều kiện | Kết quả và account assignment đối chiếu | Finance/CO |

Không phải mọi hàng luôn là một job riêng. Một tích hợp có thể gộp người và assignment trong cùng request; một hàng khác có thể qua staging. Lập lịch theo kiến trúc thật, giữ bằng chứng cho từng điều kiện.

### 7.2. Lịch cách nhau vài phút chưa bảo đảm thứ tự

Giả sử đặt job danh mục lúc 01:00 và nhân viên lúc 01:05. Nếu job danh mục mất 10 phút hoặc một record lỗi, job sau vẫn có thể bắt đầu khi phụ thuộc chưa xong.

Cần kiểm:

- Thời điểm bắt đầu và hoàn tất thật, không chỉ lịch dự kiến.
- Kết quả theo đối tượng, không chỉ trạng thái job tổng.
- Cách giữ lại hoặc từ chối record chưa đủ phụ thuộc.
- Giới hạn chờ và người theo dõi theo quy trình.
- Cách gửi bù sau sửa.
- Điều kiện nghiệp vụ trước sử dụng ở payroll.

Không chỉ tăng khoảng cách lên 30 phút rồi gọi vấn đề đã được giải quyết. Khoảng cách có thể giảm va chạm nhưng không chứng minh master đúng hoặc record hết lỗi.

### 7.3. Nhận dữ liệu, áp dụng dữ liệu và sẵn sàng nghiệp vụ

| Lớp kết quả | Ý nghĩa | Ví dụ cần tránh |
|---|---|---|
| Transport nhận | Endpoint/file receiver đã nhận | Gọi là payroll sẵn sàng |
| Request được lưu | Hệ có yêu cầu trong staging/queue | Gọi là assignment đã áp dụng |
| Áp dụng thành công | Đích ghi dữ liệu và quan hệ đúng | Gọi là quyền ứng dụng đã đúng toàn bộ |
| Sẵn sàng payroll | Các điều kiện dữ liệu/duyệt/ngoại lệ đạt | Gọi là đã tính và ghi sổ |
| Kết quả payroll | Đúng người/kỳ/số tiền/trách nhiệm | Gọi là đã thanh toán |

Một hệ có thể đã nhận NV-07 nhưng phần tổ chức chưa xong. Người kiểm cần nhìn từng phần thực tế theo mô hình sản phẩm. Không dán nhãn “nhân viên không tồn tại” nếu phần person đã có còn assignment lỗi.

### 7.4. Điều kiện chặn phải có nơi thực thi

Trong HR-07, “chặn chốt lương NV-07” là yêu cầu nghiệp vụ bắt buộc khi MAP-07 còn lỗi. Đề không chỉ định SAP error code, payroll control record hay một công tắc kỹ thuật chung.

Khi triển khai ca trong môi trường:

1. Xác định cơ chế chặn được thiết kế: validation, danh sách ngoại lệ, điều kiện release hoặc chức năng phù hợp.
2. Liên hệ MAP-07 với NV-07 và kỳ cần giữ.
3. Thử người có nhiệm vụ chốt; hồ sơ này không được đi tiếp trái yêu cầu.
4. Kiểm trạng thái chặn không làm mất record khỏi báo cáo đầy đủ.
5. Ghi điều kiện và người được phép bỏ chặn.
6. Thử lại sau đủ xác nhận.

Nếu chỉ ghi “đang chặn” trong một bảng tính mà hệ vẫn cho chốt NV-07 không có kiểm soát, phải nêu giới hạn của kiểm soát đó. Không mô tả như một chức năng SAP đã được cấu hình khi chưa có bằng chứng.

### 7.5. Bộ điều kiện sẵn sàng cho từng người/kỳ

Một record chỉ sẵn sàng khi tất cả điều kiện cần của phạm vi đã được xác nhận:

~~~text
Đúng định danh
AND đúng dữ liệu nguồn đã duyệt
AND đủ tham chiếu danh mục tại ngày cần dùng
AND đúng các khoảng assignment
AND dữ liệu pay/time đã được áp dụng đúng
AND không có ngoại lệ bắt buộc chưa xử lý
AND đủ phê duyệt trước bỏ chặn
~~~

Biểu thức là cách diễn đạt yêu cầu, không phải công thức SAP có thể chép vào cấu hình. Các điều kiện cụ thể phải được hiện thực hóa bằng cơ chế hỗ trợ.

Nếu một điều kiện không áp dụng trong kiến trúc, ghi lý do. Không bỏ tiêu chí cost center chỉ vì payroll vẫn tính được số tiền.

## 8. HR-07: chuẩn bị tập đối chiếu và mốc thời gian

### 8.1. Dữ kiện cốt lõi

| Nội dung | Giá trị |
|---|---|
| Công ty | NS01 |
| Nhân viên | NV-07 |
| Quyết định tuyển | TD-07 |
| Ngày vào làm | 01/07/2026 |
| Mã đăng nhập | U-07 |
| Quyết định điều chuyển | DC-07 |
| Ngày duyệt DC-07 | 13/07/2026 |
| Hiệu lực điều chuyển | 00:00 ngày 16/07/2026 |
| Khoảng A | 01/07–15/07, A, CC-A, QL-A |
| Khoảng B | 16/07–31/08, B, CC-B, QL-B |

Một người có hai phân công. Không tự chuyển NV-07/A và NV-07/B thành hai nhân viên hoặc hai employment. Nếu sản phẩm có mô hình employment khác, vẫn phải thực hiện đúng yêu cầu một người của ca và ghi liên hệ dữ liệu.

### 8.2. Tập dữ liệu cần mang sang đích

| Lớp | Phạm vi cần đối chiếu |
|---|---|
| Danh mục liên quan | NS01, A/B, CC-A/B và các tham chiếu bắt buộc của môi trường |
| Người | NV-07 và liên hệ khóa đích |
| Phân công lịch sử | A đến hết 15/07, dùng cho công và OT-07 ngày 14/07 |
| Phân công mới | B từ 16/07 |
| Công lần đầu | TS-A/B đã duyệt đến 18:00 ngày 31/07 |
| Bổ sung | OT-07 ngày gốc 14/07, duyệt 06/08 |
| Ngoại lệ | MAP-07 cùng trạng thái chặn và thử lại |
| Chứng cứ hậu kiểm | Chi phí CC-A/B và hai cách xem thời gian |

Chưa có mã hệ nguồn/đích, request ID, add-on hoặc lịch job cụ thể trong đề. Đọc chúng từ môi trường khi thực hành, không tự đặt rồi nói đã quan sát.

### 8.3. Trình tự chuẩn theo điều kiện nghiệp vụ

~~~text
Chuẩn bị và đối chiếu danh mục cần dùng
    → nhận diện đúng NV-07 từ TD-07
    → áp dụng A và B theo DC-07 đúng hiệu lực
    → đối chiếu đích ở 15/07 và 16/07
    → nhận công/thù lao đã duyệt đúng ngày/trách nhiệm
    → kiểm trước chốt, gồm MAP-07 nếu có
    → payroll và chứng từ chi phí
    → đối chiếu hồi tố theo ngày gốc khi phát sinh
~~~

Nếu dữ liệu được tiếp nhận sớm và giữ chờ trong staging, ghi rõ record đang chờ và điều kiện áp dụng. Không phải xóa request chỉ vì nó đến trước danh mục trong một ca có cơ chế chờ hợp lệ.

### 8.4. Kiểm trước ngày hiệu lực

Sau khi DC-07 được duyệt nhưng trước 16/07, cần xác nhận:

- Khoảng A chưa bị chuyển sớm về B.
- B được lưu là thay đổi tương lai nếu giải pháp hỗ trợ và luồng chọn có truyền.
- Ngày bắt đầu B vẫn 16/07.
- Các danh mục B/CC-B cần dùng được chuẩn bị theo lịch.
- Cơ chế đến ngày có hiệu lực không phụ thuộc việc người dùng phải sửa lại DC-07 một lần nữa.
- Quyền hoặc tác vụ liên quan được kiểm riêng theo phạm vi.

Nếu luồng period-based chưa trả B vì B nằm ngoài kỳ đánh giá hiện tại, có thể là hành vi theo thiết kế. Phải kiểm kỳ tiếp theo sẽ chọn được và dữ liệu sẵn sàng trước sử dụng, không gọi đó là mất dữ liệu chỉ từ một lần trích.

### 8.5. Kiểm tại ngày biên và sau gửi lại

| Mốc kiểm | Dữ liệu phải dùng |
|---|---|
| 15/07 | A/CC-A/QL-A |
| 16/07 | B/CC-B/QL-B |
| 31/07 | B hiện hành; lịch sử A vẫn truy được |
| 06/08 cho OT-07 | Dữ liệu ngày 14/07 là A/CC-A |
| Gửi lại DC-07 | Không đổi ngày hoặc tạo khoảng thứ ba |
| Gửi lại TD-07 | Không tạo người thứ hai |

Không chỉ đếm hai dòng lịch sử. Phải đọc khóa người, ngày, đơn vị và trung tâm trên mỗi dòng. Hai dòng đúng số lượng vẫn có thể cùng mang CC-A.

## 9. Thực hành nhánh MAP-07

### 9.1. Tái hiện lỗi đã được giao

Trên môi trường/bản sao được chuẩn bị, hệ đích chưa có CC-B khi nhận DC-07. Kết quả mong đợi theo ca:

~~~text
Ngoại lệ MAP-07
Nhân viên: NV-07
Quyết định: DC-07
Phụ thuộc thiếu: CC-B tại đích
Tác động: chặn chốt lương hồ sơ này
Giữ nguồn đúng: B/CC-B từ 16/07
Không fallback toàn tháng về CC-A
~~~

MAP-07 là mã ngoại lệ của ca, không phải mã message SAP chuẩn. Dùng thêm lỗi kỹ thuật thật nếu môi trường có cung cấp, nhưng không thay nguyên nhân nghiệp vụ đã cho bằng một giả định khác.

### 9.2. Bằng chứng ở trạng thái lỗi

| Bằng chứng | Cần thể hiện |
|---|---|
| Nguồn DC-07 | Nội dung, ngày duyệt và hiệu lực đúng |
| Danh mục nguồn | CC-B theo nguồn có thẩm quyền |
| Trích xuất/request | Đúng NV-07, CC-B và khoảng B |
| Đích | CC-B chưa có theo nhánh lỗi; phần hồ sơ đã có nếu có |
| Monitor/log | Request, target, thời gian và kết quả |
| Chặn nghiệp vụ | NV-07 chưa được chốt khi MAP-07 mở |
| Định danh | Không tạo thêm NV-07 trong lúc lỗi |

Không làm lộ payroll hoặc dữ liệu cá nhân không cần thiết trong log đính kèm. Mã giả NV-07, tham chiếu DC-07 và trường lỗi thường đủ giải thích tình huống học tập.

### 9.3. Khắc phục phụ thuộc trước xử lý record

Theo đúng đề:

1. Giữ MAP-07 và trạng thái chặn.
2. Đồng bộ CC-B qua đường danh mục được thiết kế.
3. Kiểm nó đã được ghi ở **đúng hệ đích**, không chỉ ở middleware.
4. Kiểm khóa/mapping, phạm vi và ngày cần dùng.
5. Gửi bù DC-07 bằng cơ chế được hỗ trợ.
6. Chạy xử lý lại nếu giải pháp tách nhận và áp dụng.
7. Đọc hai khoảng NV-07/A và NV-07/B tại đích.
8. Đối chiếu với nguồn và xác nhận không hở/chồng/trùng.
9. Đối chiếu phần công/payroll chịu ảnh hưởng.
10. HR và kế toán ký xác nhận.
11. Chỉ sau đủ điều kiện mới bỏ chặn.

Không tự đặt giờ hoặc ngày gửi bù cụ thể vì đề chưa cho. Trong biên bản thực hành điền thời gian quan sát thật.

### 9.4. Điều kiện bỏ chặn có thể kiểm được

| Tiêu chí | Mong đợi |
|---|---|
| CC-B | Có, đúng khóa/ngữ cảnh/hiệu lực cần dùng |
| NV-07 | Một nhân viên, đúng liên hệ nguồn–đích |
| A | 01/07–15/07, CC-A, QL-A |
| B | 16/07–31/08, CC-B, QL-B |
| Hở/chồng | Không |
| Retry | Không tạo người hoặc phân công thừa |
| Công | Đúng TS-A/B và các ngày gốc đã được duyệt |
| Chi phí đầu tiên | CC-A 4.400.000; CC-B 5.300.000 |
| Xác nhận | HR và kế toán đã ký |
| Ngoại lệ | Có dấu vết sửa, gửi bù, thử lại và quyết định bỏ chặn |

Nếu kế toán chưa ký, trạng thái “kỹ thuật đã sửa” có thể đúng nhưng chưa đủ để bỏ chặn theo ca. Không gộp hai trạng thái thành một nhãn Completed không giải thích.

### 9.5. Không fallback về CC-A

Phương án gán toàn tháng về CC-A sẽ làm mất trách nhiệm chi phí của B. Với L-07:

~~~text
Đúng: A 4.400.000, B 5.300.000
Fallback sai: A 9.700.000, B 0
Chênh phân bố: A thừa 5.300.000, B thiếu 5.300.000
Tổng công ty: vẫn 9.700.000
~~~

Do đó tổng công ty bằng nhau không chứng minh đồng bộ đúng. Đối chiếu phân bố là phép kiểm bắt buộc, không được thay bằng cân Nợ/Có.

### 9.6. Chặn đúng hồ sơ và giữ tập đầy đủ

Danh sách trạng thái của đợt phải giữ NV-07 trong nhóm lỗi/chờ. Nếu một báo cáo chỉ lấy Success, cần có báo cáo completeness cho biết ai chưa hoàn tất.

Ví dụ cách ghi cho NV-07:

| Lớp | Trước sửa | Sau sửa và xác nhận |
|---|---|---|
| Nhận DC-07 | Có lỗi phụ thuộc theo ca | Đã gửi bù/nhận lại |
| Áp dụng assignment | Chưa đủ điều kiện | Hai khoảng đúng |
| Sẵn sàng chốt | Bị chặn | Được bỏ chặn theo phê duyệt |
| Chi phí kiểm chứng | Chưa kết luận | A/B đúng phân bố |
| Hoàn tất MAP-07 | Chưa | Có bằng chứng và xác nhận |

Các nhãn được dùng để diễn đạt bài học; tên trạng thái thật phụ thuộc hệ. Không tự sửa trạng thái monitor tiêu chuẩn bằng tay để khớp bảng.


## 10. Gửi lại, dữ liệu đến sai thứ tự và xử lý một phần

### 10.1. Phân biệt sự kiện và lần truyền

TD-07/DC-07 là tham chiếu nghiệp vụ. Một quyết định có thể có nhiều lần truyền, mỗi lần có request/message ID khác. Không coi Message ID mới là một nhân viên hoặc một phân công mới.

Theo HR-07:

- Gửi lại TD-07 cùng mã và nội dung vẫn một nhân viên.
- Gửi lại DC-07 cùng mã/nội dung vẫn đúng hai khoảng.
- Phát lại OT-07 và BK-RET-07 không sinh bảng, chi phí hay khoản chi thứ hai.

Đây là yêu cầu nghiệm thu của ca. Người triển khai phải chứng minh cơ chế được hỗ trợ trong luồng thật; không khẳng định tự động đúng chỉ vì một API dùng từ upsert.

### 10.2. Ma trận xử lý yêu cầu lặp

| Trường hợp | Cần kiểm chứng |
|---|---|
| Cùng quyết định, cùng nội dung, đã hoàn tất | Nhận diện kết quả đã tồn tại, không tạo thêm |
| Cùng quyết định, lần trước chưa áp dụng vì thiếu CC-B | Sau sửa phụ thuộc, áp dụng đúng một lần |
| Đã có person nhưng assignment lỗi | Giữ liên hệ person, xử lý phần còn thiếu |
| Cùng mã nhưng nội dung khác | Chuyển quy trình phiên bản/sửa đổi, không coi là bản lặp giống hệt |
| Hai request đến gần đồng thời | Không cấp hai kết quả trái thiết kế |
| Record cũ đến sau record mới | Không âm thầm ghi lùi trạng thái mới đúng |
| Bản tin hủy/sửa | Được hiểu theo hợp đồng dữ liệu, không tự xóa lịch sử hợp lệ |

Ca chưa cho một phiên bản sửa khác của DC-07. Các hàng về xung đột/record cũ là tình huống kiểm thiết kế riêng, không bổ sung quyết định vào HR-07.

### 10.3. Không lấy thời điểm đến làm thứ tự nghiệp vụ

Nếu hệ nhận hai ảnh chụp khác nhau, ảnh đến muộn chưa chắc là ảnh mới hơn. Cần biết source revision, timestamp, sequence hoặc mô hình full/delta của giao diện, nếu có.

Không tự quy định mọi field đều có một version counter. Nếu chuẩn tích hợp không cung cấp kiểu đó, dùng cơ chế query/reprocessing và xác minh nguồn của sản phẩm. Khi không xác định được, giữ ngoại lệ để người có trách nhiệm quyết định thay vì ghi đè theo “last arrival wins”.

Một phép thử có ích trên bản sao là gửi lại dữ liệu cũ qua đường kiểm thử được hỗ trợ sau khi DC-07 đã đúng. Kết quả cuối không được làm mất B hoặc đổi ngày 16/07 ngoài quy trình. Cần lưu dữ liệu đã dùng và kết quả thực tế; không giả mạo giao thức của hệ thật.

### 10.4. Xử lý một phần phải giữ liên hệ

Tại thời điểm lỗi, có thể đã có:

- Định danh NV-07 ở đích.
- Khoảng A.
- Yêu cầu B chờ xử lý.
- Một phản hồi kỹ thuật thành công.
- Một lỗi áp dụng do CC-B.

Không lặp lại bước tạo người từ đầu chỉ vì toàn chuỗi chưa hoàn tất. Trước retry, đọc đối tượng đã có, khóa liên hệ và trạng thái áp dụng.

Cũng không xóa hết NV-07 rồi tạo lại để làm monitor xanh. Hồ sơ có thể đã liên hệ công, quyền hoặc kết quả nghiệp vụ; sửa/xóa phải theo quy trình sản phẩm và phạm vi ảnh hưởng được xác định.

### 10.5. Kết quả ròng và lịch sử kỹ thuật

Nhiều log hoặc request không nhất thiết là dữ liệu trùng; một cơ chế có thể ghi retry, thay thế hoặc trạng thái cũ. Kiểm đồng thời:

~~~text
Một người NV-07
Hai phân công theo đúng đề
Không khoảng thừa
Không tác động tiền lặp
Có lịch sử lần gửi, lỗi và thử lại
~~~

Không xóa log retry chỉ để số dòng kỹ thuật về một. Log là bằng chứng cho cách hệ xử lý; mục tiêu là kết quả nghiệp vụ đúng và có thể truy vết.

## 11. Đối chiếu đến công và chi phí

### 11.1. Dữ kiện đầu vào lần đầu

Tại **18:00 ngày 31/07**, công đã được QL-A/QL-B duyệt theo phần của mình:

| Bảng công | Trung tâm | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |

Lịch giả lập thứ Hai–thứ Sáu, 8 giờ/ngày. Tổng 184 giờ theo lịch, gồm 176 thực làm trong ca và 8 phép có lương ngày 09/07. Số dư phép đầu 16, cuối 8 giờ. Bốn giờ thêm B thuộc 21/07 và nằm ngoài giờ thường.

Đơn giá thường/phép 50.000 đồng/giờ; làm thêm trả trọn 75.000 đồng/giờ. Không có phụ cấp khác.

### 11.2. Kiểm thời gian trước kiểm tiền

| Phạm vi | Giờ lịch | Giờ thường | Giờ phép | Giờ thêm ban đầu |
|---|---:|---:|---:|---:|
| A đến 15/07 | 88 | 80 | 8 | 0 |
| B từ 16/07 | 96 | 96 | 0 | 4 |
| **Tổng** | **184** | **176** | **8** | **4** |

Cầu nối này giúp phát hiện assignment thiếu khoảng A hoặc B. Nếu chỉ có B hiện tại, không thể tự suy 80 giờ thường và 8 giờ phép A đều thuộc B.

Không cộng overtime vào lịch để tạo tổng 188 giờ theo lịch. Không chuyển giờ phép thành giờ thực làm để cân số.

### 11.3. Kiểm tiền và chứng từ chi phí

~~~text
A = (80 + 8) × 50.000 = 4.400.000
B = 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000
L-07 = 9.700.000
~~~

| Ngày | Chứng từ | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |

Phải truy được cả hai hướng:

~~~text
DC-07 và khoảng ngày → TS-A/B → L-07 → JL-07-A/B

JL-07-A/B → kết quả/đầu vào liên quan → khoảng ngày
    → quyết định và cost center có hiệu lực
~~~

Các mã JL là chứng từ giả lập của đề. Khi dùng SAP, ghi posting run/document và accounting document thật được liên hệ; không tạo số chứng từ kỹ thuật thay thế trong bài.

### 11.4. Không nhầm chi phí với tiền còn thanh toán

HR-07 có ADV-07 ngày 10/07 là 1.000.000, OFF-07 cấn trừ ngày 31/07. Sau cấn trừ, tạm ứng bằng 0 và lương còn phải trả 8.700.000. BK-07 ngày 03/08 thanh toán 8.700.000; biên nhận CHI-07 chưa đủ tất toán.

Phần này chỉ dùng để ngăn một kết luận sai: bảng lương nhận 9.700.000 và file chi 8.700.000 không tự chứng minh lỗi đồng bộ 1.000.000. Chênh lệch có cầu nối tạm ứng theo đề.

Không sửa số công hoặc cost center để làm tổng chi bằng số chi phí. Cần so cùng tầng nghiệp vụ.

## 12. Bổ sung muộn và khả năng dùng lịch sử

### 12.1. OT-07 là phép thử về ngày gốc

Ngày 05/08, QL-A xác nhận OT-07 bị bỏ sót gồm 2 giờ thêm **14/07**. HR duyệt bổ sung ngày 06/08 qua hồi tố. L-07 giữ nguyên, RET-07 chỉ ghi chênh 150.000.

~~~text
Ngày gốc 14/07 → A/CC-A
Ngày xử lý bổ sung 06/08 → không đổi trách nhiệm ngày gốc
2 × 75.000 = 150.000
~~~

Đây là phép thử rằng đồng bộ không chỉ phục vụ ảnh hiện tại. Nó phải cho quy trình được giao sử dụng đúng quan hệ lịch sử cần thiết, hoặc có nguồn lịch sử được thiết kế rõ.

Không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A. Nhóm lương đọc phiếu đã duyệt qua đúng quy trình; không sửa trực tiếp L-07 hoặc tự duyệt tệp chi.

### 12.2. Chứng từ và hai trục thời gian

| Ngày | Chứng từ | Tác động |
|---|---|---|
| 06/08 | JL-RET-07 | Chi phí CC-A/Có lương phải trả 150.000 |
| 07/08 | BK-RET-07 | Lương phải trả/Tiền gửi 150.000 |

Theo kỳ ghi sổ:

~~~text
Tháng 7: 9.700.000
Tháng 8:   150.000
Tổng:    9.850.000
~~~

Theo tháng làm việc sau hồi tố:

~~~text
CC-A: 4.550.000
CC-B: 5.300.000
Tổng: 9.850.000
~~~

Chỉ xét các chứng từ nêu trong đề, không tính payroll thường kỳ tháng 8. Hai tổng là hai cách nhóm cùng phạm vi, không cộng lại thành gấp đôi.

### 12.3. Bộ lọc “đổi hôm nay” dễ bỏ dữ kiện

Một OT ngày 14/07 có thể được duyệt tháng 8. Nếu giao diện chỉ lấy ngày công thuộc tháng 8, nó sẽ không chứa OT-07 dù mới được duyệt. Ngược lại, chỉ lấy mọi thứ được sửa trong tháng 8 mà không giữ ngày gốc có thể gán sai trách nhiệm.

Hợp đồng dữ liệu cần nói rõ cách chọn điều chỉnh hồi tố: ngày thay đổi/phê duyệt, ngày nghiệp vụ và khoảng kỳ cần xử lý. Phải dùng cơ chế API/luồng hỗ trợ, không ghép filter tùy ý từ ví dụ khác.

### 12.4. Phát lại và số tiền ròng

Theo HR-07, CHI-RET-07 có một dòng 150.000. Phát lại OT-07 hoặc BK-RET-07 không tạo bảng, chi phí hoặc khoản chi thứ hai.

Sau 07/08:

| Nội dung | Kết quả theo ca |
|---|---:|
| Tổng chi phí trong phạm vi | 9.850.000 |
| Tổng hai tệp lương | 8.850.000 |
| Tiền tạm ứng đã chi | 1.000.000 |
| Tổng tiền ra | 9.850.000 |
| Tạm ứng cuối | 0 |
| Lương phải trả cuối | 0 |

Không dùng số dư cuối 0 làm kiểm duy nhất. Một cặp chi phí và khoản chi bị lặp có thể vẫn làm phải trả về 0. Phải kiểm tham chiếu, số phát sinh và tác động ròng.

## 13. Đồng bộ dữ liệu không tự chứng minh đồng bộ quyền

### 13.1. Kiểm riêng ba kết quả

| Kết quả | Cách xác minh |
|---|---|
| Phân công đúng | A/B và ngày hiệu lực ở nguồn/đích |
| Quyền đúng | Giao dịch A/B và dữ liệu nhạy cảm bằng đúng user |
| Payroll đúng | Công, số tiền, cost center và chứng từ |

NV-07 có B/CC-B đúng trong HR không tự chứng minh U-07 thực hiện được giao dịch B. Ngược lại, U-07 tạo được một yêu cầu B không chứng minh payroll đã nhận DC-07 đầy đủ.

### 13.2. Nhánh INC-07 và quyền cũ

Theo nhánh Fiori riêng, 08:10 ngày 16/07 U-07 thấy ứng dụng nhưng thao tác B bị từ chối. INC-07 xác định vai trò mới thiếu phạm vi B. Sau phê duyệt/chỉnh đúng, 09:00 phiên mới: B thành công, A vẫn bị từ chối.

Nhánh giữ nhầm vai trò A trên bản sao phải thu hồi đúng nguồn cấp và thử lại bằng phiên mới. Không tạo U-07-B để che lỗi; vẫn một NV-07 và U-07.

Các nhánh này giúp xác định ranh giới xử lý. Nếu dữ liệu B đúng mà giao dịch bị từ chối do scope, chuyển đến nhóm quyền với bằng chứng; không chạy lại toàn bộ danh mục hoặc đổi cost center cho hết lỗi.

### 13.3. Ngày kết thúc và báo cáo

TV-07 hiệu lực 00:00 ngày 01/09 được thử riêng trên bản sao, không tính thêm lương. U-07 phải bị từ chối đăng nhập/giao dịch sau nghỉ; chỉ người có quyền lưu trữ tra lịch sử đúng phạm vi.

Về số người: thêm 9 người nền A và 7 người nền B chỉ để đếm, không đưa vào payroll thử.

| Mốc | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 và 31/07 | 9 | 8 | 17 |
| Sau TV-07 trong nhánh riêng | Theo phạm vi | Theo phạm vi | 16 |

BI-A chỉ thấy tổng A, BI-AB thấy cả hai, BI-0 không thấy dữ liệu. Cả ba không được xem lương cá nhân qua drilldown hoặc xuất file. Kiểm số liệu bằng đúng tài khoản; một báo cáo thiếu B vì quyền BI-A không phải bằng chứng danh mục B chưa đồng bộ.

## 14. Bộ thử về mốc hiệu lực và thứ tự

Các mã dưới đây là gợi ý tổ chức test, không phải SAP transaction hoặc dữ kiện bổ sung của HR-07.

| Ca kiểm | Điều kiện | Kết quả cần chứng minh |
|---|---|---|
| SYNC-01 | Danh mục và nhân viên đủ | Hai khoảng A/B đúng |
| SYNC-02 | DC-07 đến khi thiếu CC-B | MAP-07, chặn chốt, không fallback |
| SYNC-03 | CC-B đã gửi nhưng chưa áp dụng | Chưa coi assignment/payroll sẵn sàng |
| SYNC-04 | CC-B có sai mã/ngữ cảnh | Phát hiện mapping, không ghép theo tên |
| SYNC-05 | CC-B không bao phủ ngày dùng | Phát hiện lỗi hiệu lực |
| SYNC-06 | Gửi bù DC-07 sau sửa | Đúng ngày 16/07, không lấy ngày gửi lại |
| SYNC-07 | Replay TD-07/DC-07 | Một nhân viên, đúng hai khoảng |
| SYNC-08 | Đã tạo person, assignment lỗi | Không tạo person thứ hai |
| SYNC-09 | Dữ liệu tương lai đã nhập | Được chọn/áp dụng đúng mô hình khi đến kỳ |
| SYNC-10 | Phạm vi lịch sử quá muộn | Phát hiện thiếu dữ liệu A cần cho 14/07 |
| SYNC-11 | Thay đổi hồi tố OT-07 | 150.000 về A, không mất ngày gốc |
| SYNC-12 | Một phần đợt lỗi | Tập lỗi đầy đủ, không gọi toàn đợt hoàn tất |
| SYNC-13 | Timestamp UTC ở ngày trước | Giải thích đúng mốc giờ Việt Nam |
| SYNC-14 | Quyền B thiếu dù dữ liệu đúng | Chuyển lỗi quyền, không sửa dữ liệu đúng |

Mỗi ca cần có kết quả mong đợi ở **nguồn, luồng truyền, đích và nghiệp vụ tiếp theo**. Không chỉ ghi pass ở một tầng.

### 14.1. Mẫu một ca kiểm

~~~text
Mã ca:
Sản phẩm/release/add-on:
Hệ nguồn và hệ đích:
Population:
Loại dữ liệu và phụ thuộc:
Khóa nghiệp vụ / khóa nguồn–đích:
Ngày hiệu lực:
Timestamp và timezone:
Phạm vi query/delta/FTSD nếu áp dụng:
Điều kiện ban đầu:
Hành động:
Mong đợi ở transport/staging:
Mong đợi ở dữ liệu đích:
Mong đợi về chặn/bỏ chặn:
Mong đợi về công/payroll/cost center:
Kết quả quan sát:
Monitor/log/request ID:
Phê duyệt và người thực hiện:
Kết quả thử lại:
Giới hạn chưa kiểm:
~~~

Nếu chưa chạy môi trường, để “chưa thực hiện” ở phần quan sát. Nếu không có quyền xem, ghi giới hạn và yêu cầu người đúng vai trò cung cấp bằng chứng; không gọi dữ liệu là không có.

## 15. Bài thực hành tự đối chiếu

### 15.1. Đề bài

Dùng đúng HR-07. Các tình huống kiểm lỗi là các nhánh độc lập; không cộng giả định với nhau.

1. Lập sơ đồ phụ thuộc cho CC-B, NV-07, DC-07, TS-B và L-07.
2. Phân biệt ngày 13/07, 16/07 và mốc 18:00 ngày 31/07.
3. Viết hai khoảng ngày mong đợi ở đích. Nếu A kết thúc 16/07 và B cũng bắt đầu 16/07 theo mô hình “đến hết ngày”, sai ở đâu?
4. MAP-07 phải chặn gì? Những cách sửa nào bị ca bác?
5. CC-B đã có ở middleware nhưng chưa thấy tại payroll. Có thể bỏ chặn không?
6. Sau đồng bộ CC-B, gửi bù DC-07 nhận thành công. Cần kiểm gì nữa?
7. Vì sao lịch job danh mục 01:00 và nhân viên 01:05 chưa đủ đảm bảo?
8. Nếu query chỉ trả B hiện tại, cần làm gì để chứng minh có đủ dữ liệu cho OT-07 ngày 14/07?
9. Nếu cùng TD-07/DC-07 được gửi lại, những số lượng/khoảng nào phải giữ nguyên?
10. Tính L-07 và phân bố A/B để kiểm hệ quả assignment.
11. Tại sao RET-07 ghi tháng 8 vẫn thuộc CC-A?
12. Nêu bằng chứng giúp phân biệt lỗi dữ liệu với lỗi quyền INC-07.
13. Quy đổi 00:00 ngày 16/07 giờ Việt Nam sang UTC. Có đổi effective date trong hồ sơ thành ngày UTC không?
14. Một đợt query đã lấy DC-07 nhưng record lỗi. Vì sao lần delta sau không được mặc định sẽ tự lấy lại? Hướng xử lý là gì?
15. Điều kiện nào phải có trước khi đóng MAP-07 và bỏ chặn?

### 15.2. Phần tự đối chiếu

**Câu 1:** CC-B cần hợp lệ ở đích khi assignment sử dụng; NV-07 cần được nhận diện đúng; DC-07 tạo khoảng B đúng 16/07; TS-B gắn đúng người/ngày/CC-B; L-07 chỉ dùng dữ liệu đã sẵn sàng. Có thể nhận sớm vào staging theo giải pháp, nhưng không sử dụng thiếu phụ thuộc.

**Câu 2:** 13/07 là duyệt quyết định; 16/07 là hiệu lực; 18:00 ngày 31/07 là chốt công lần đầu. Không thay một mốc bằng mốc khác.

**Câu 3:** A 01–15/07; B 16/07–31/08. Nếu cả hai chứa 16/07 thì chồng ngày. Cần biểu diễn đúng mô hình khoảng của giao diện.

**Câu 4:** Chặn chốt lương NV-07; không tự gán toàn tháng về CC-A, không đổi ngày, không tạo người khác. Giữ nguồn đúng và xử lý phụ thuộc.

**Câu 5:** Chưa. Đích sử dụng cần có CC-B đúng khóa, ngữ cảnh và hiệu lực. Middleware nhận chưa phải áp dụng ở payroll.

**Câu 6:** Kiểm hai khoảng, không hở/chồng, một người, không assignment lặp, công/payroll đúng, HR/kế toán xác nhận. Phản hồi nhận thành công mới là một phần.

**Câu 7:** Job danh mục có thể chưa xong hoặc lỗi record. Phải có kiểm hoàn tất và điều kiện chờ/chặn theo đối tượng.

**Câu 8:** Kiểm phạm vi lịch sử ở đích hoặc nguồn lịch sử được thiết kế; xem FTSD/query/cutover nếu áp dụng. Không đổi OT sang B hoặc đổi ngày gốc.

**Câu 9:** Một nhân viên; vẫn hai phân công A/B đúng nội dung và ngày. Log có thể có nhiều lần truyền, không tạo tác động nghiệp vụ lặp.

**Câu 10:** A=(80+8)×50.000=4.400.000; B=96×50.000+4×75.000+200.000=5.300.000; tổng 9.700.000. OT trả trọn, không thêm base.

**Câu 11:** Ngày làm việc gốc 14/07 thuộc A; 06/08 chỉ là ngày duyệt/ghi bổ sung theo ca. RET-07 là chênh 150.000.

**Câu 12:** Đối chiếu hồ sơ B/CC-B ở đích với lỗi giao dịch U-07. INC-07 đã xác định role thiếu scope B; sửa đúng, thử 09:00 phiên mới: B thành công, A bị từ chối.

**Câu 13:** 17:00 ngày 15/07/2026 UTC. Không đổi ngày hiệu lực chỉ vì log UTC; phân biệt date nghiệp vụ với timestamp.

**Câu 14:** Delta có thể chỉ lấy thay đổi mới, trong khi DC-07 đã được đọc. Dùng danh sách yêu cầu lỗi/reprocess/gửi bù hoặc full load phạm vi theo cơ chế hỗ trợ; không reset checkpoint tùy tiện.

**Câu 15:** CC-B đúng tại đích; DC-07 đã áp dụng; A/B đủ lịch sử/hiệu lực; một người, không lặp; đầu vào và chi phí đối chiếu; bằng chứng xử lý lại; HR và kế toán ký. Sau đó mới bỏ chặn.

## 16. Hồ sơ bàn giao và tiêu chí hoàn tất

### 16.1. Ma trận trách nhiệm

| Công việc | Vai trò cần được xác định |
|---|---|
| Xác nhận quyết định và hiệu lực | HR |
| Xác nhận master và trách nhiệm chi phí | Chủ dữ liệu tài chính/kế toán theo thiết kế |
| Sửa mapping/luồng | Nhóm triển khai tích hợp được giao |
| Theo dõi job và xử lý yêu cầu | Nhóm vận hành theo quyền |
| Đối chiếu A/B đến công và chứng từ | SAP Functional |
| Xác nhận quyền cũ/mới | Operations và chủ ứng dụng |
| Xác nhận số người/báo cáo | Data Analytics theo vai trò |
| Bỏ chặn MAP-07 | Chỉ sau HR và kế toán xác nhận theo ca |

Không tự biến nhóm tích hợp thành người quyết định ngày hire hoặc cost center nghiệp vụ. Sửa kỹ thuật và xác nhận nội dung là hai trách nhiệm cần phối hợp.

### 16.2. Bằng chứng tối thiểu của HP-005

- Bản đồ nguồn–đích và phiên bản/add-on thực tế.
- Các đối tượng phụ thuộc cùng khóa, mapping và phạm vi hiệu lực.
- DC-07 đúng ngày duyệt/hiệu lực.
- Hai khoảng A/B ở nguồn và đích, kiểm ngày 15/07 và 16/07.
- MAP-07 trước sửa, trạng thái chặn, CC-B sau đồng bộ.
- Gửi bù/chạy lại và đối chiếu không nhân bản.
- HR/kế toán xác nhận trước bỏ chặn.
- Cầu nối TS-A/B → L-07 → chi phí 4.400.000/5.300.000.
- OT-07/RET-07 chứng minh còn dùng đúng lịch sử A.
- Kết quả replay không tạo chi phí/khoản chi thứ hai.
- Điều kiện query/FTSD/delta và timezone nếu liên quan.
- Các giới hạn chưa quan sát hoặc ngoài phạm vi.

Không cần chép toàn bộ ca vào mỗi biên bản. Chỉ lưu đủ dữ kiện của nhánh, khóa liên hệ và bằng chứng để người khác tái lập.

### 16.3. Những cách kết luận cần tránh

| Kết luận vội vàng | Cách xác minh đúng |
|---|---|
| Danh mục chạy trước 5 phút nên nhân viên chắc đúng | Kiểm kết quả đích và phụ thuộc thực sự |
| Transport success nghĩa là đã cập nhật infotype | Kiểm staging/xử lý theo add-on |
| Mọi S/4HANA dùng cùng monitor cũ | Xác nhận PA_SE_IN/ECS4HCM và release |
| Có CC-B hôm nay là đủ | Kiểm ngày sử dụng và ngữ cảnh |
| Gửi bù phải đổi ngày hiệu lực | Giữ đúng DC-07 và ngày 16/07 |
| Delta tự lấy lại mọi record lỗi | Kiểm cơ chế retry và tập lỗi |
| FTSD mới sẽ tự sửa toàn bộ lịch sử | Đọc quy tắc full load/chuyển nguồn và đối chiếu |
| Hai dòng phân công là hai nhân viên | Đọc đúng định danh và khoảng thời gian |
| Tổng chi phí đúng thì assignment đúng | Kiểm phân bố CC-A/B |
| Quyền B đúng chứng minh payroll nhận đủ | Kiểm dữ liệu, quyền và kết quả riêng |
| Hồi tố lấy cost center hiện tại | Dùng ngày gốc 14/07 theo ca |
| Xóa log/lỗi làm monitor hết đỏ là hoàn tất | Chứng minh dữ liệu và nghiệp vụ đã đúng |

Một chuỗi đồng bộ hoàn tất phải trả lời được **dữ liệu nào phụ thuộc đối tượng nào, ở hệ nào, có hiệu lực khi nào, đã được áp dụng tới đâu và bằng chứng nào cho phép bước tiếp sử dụng nó**. Với HR-07, điều cốt lõi là giữ đúng A đến 15/07, B từ 16/07, xử lý CC-B trước khi chốt NV-07 và bảo toàn lịch sử A cho khoản OT-07.
