# Thiết lập lịch làm việc, loại nghỉ và quy tắc tích lũy rồi đối chiếu công đã duyệt với đầu vào lương

## 1. Mục tiêu và phạm vi

Một ngày nghỉ có thể đồng thời làm giảm số dư phép và được trả lương. Một giờ làm thêm có thể nằm ngoài giờ theo lịch nhưng chưa được phép đưa vào payroll vì còn chờ duyệt. Một thay đổi cost center giữa tháng có thể không làm tổng giờ đổi, trong khi chi phí phải được chia đúng hai đơn vị. Những quan hệ này cần được thiết kế và kiểm chứng riêng.

Trong SAP Functional, thiết lập thời gian phải nối được ba lớp: dữ liệu chủ và quy tắc, giao dịch công đã được chấp thuận, rồi đầu vào được payroll sử dụng. Bài này thuộc chương **Vòng đời nhân sự**, kết hợp cấu hình có liên quan với đối chiếu nhân sự, payroll và trách nhiệm chi phí.

Sau bài học, người học cần:

- Xác định lịch làm việc và các đối tượng thời gian có hiệu lực cho đúng nhân viên, đúng ngày.
- Phân biệt loại nghỉ, cách đếm, trừ phép và cách trả lương.
- Viết quy tắc tích lũy có thể tính lại và kiểm tra được.
- Đối chiếu giờ theo lịch, giờ làm trong ca, phép có lương và làm thêm mà không cộng trùng.
- Xác minh chỉ dữ liệu đủ điều kiện được chuyển vào payroll, giữ được ngày làm việc gốc và cost center.
- Xử lý thay đổi, hủy, gửi lại và hồi tố mà không tạo thêm giờ, phép hoặc chi phí ngoài yêu cầu.

Ca chính là **HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm**, mã ngữ cảnh **nhan-su-tien-luong**. Các số tiền, lịch và hạch toán trong ca chỉ phục vụ kiểm thử; bỏ qua thuế, bảo hiểm và các khoản ngoài đề. Dùng giờ Việt Nam, tiền VND; không dùng hồ sơ, tài khoản hoặc dữ liệu ngân hàng thật.

Bài không tuyên bố đã cấu hình hoặc chạy SAP. Các bảng đáp án là kết quả mong đợi. Khi thực hành, kết quả quan sát phải được ghi riêng cùng môi trường, tài khoản, thời gian và bằng chứng.

## 2. Chọn đúng mô hình thời gian đang sử dụng

### 2.1. Không đồng nhất SAP HCM với SuccessFactors Time Management

SAP HCM có các cơ chế quản lý lịch, ghi nhận thời gian, vắng mặt và đánh giá thời gian. Time evaluation có thể tạo các wage type liên quan thưởng hoặc làm thêm để phục vụ payroll; cách ghi có thể là ghi đầy đủ thực tế hoặc ghi các sai lệch so với lịch. [SAP Help — Personnel Time Management](https://help.sap.com/docs/HR_RENEWAL/28cb35be3518492c9ac9786bb7cf468d/3233e153a217424de10000000a174cb4.html)

SuccessFactors có các đối tượng Time Off, Time Sheet và những khả năng mở rộng thuộc Time Tracking. Không nên dùng tên chức năng trong một sản phẩm để suy rằng sản phẩm khác có cùng mô hình hoặc quyền sử dụng. Tài liệu SAP nêu Time Tracking mở rộng khả năng Time Sheet của Employee Central Time Management; một số cấu hình như kỳ phê duyệt linh hoạt phải được kiểm theo phạm vi được hỗ trợ. [SAP Help — Implementation of SAP SuccessFactors Time Tracking](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/implementation-of-sap-successfactors-time-tracking?source=redirect)

Trước khi thao tác, cần ghi:

| Câu hỏi | Thông tin phải xác nhận |
|---|---|
| Nơi quản lý lịch và phép | SAP HCM, SuccessFactors hoặc hệ khác |
| Nơi nhân viên ghi công | Ứng dụng và cách ghi đang dùng |
| Nơi duyệt | Công cụ, vai trò và phạm vi từng loại dữ liệu |
| Nơi tính kết quả thời gian | Time valuation, time evaluation hoặc quy tắc khác đã thiết kế |
| Nơi tính lương | ECP, payroll trong SAP HCM hoặc nhà cung cấp khác |
| Phương án tích hợp | Giao diện, mapping, lịch truyền, phản hồi và monitor phù hợp |
| Phiên bản | Sản phẩm/release, tính năng và nội dung được triển khai |
| Population | Nhóm nhân viên, pháp nhân và quốc gia trong phạm vi |

Bài dùng tên đối tượng SAP để định hướng. Không nhập nguyên các mã giả định của bài vào sản phẩm nếu chưa có thiết kế dữ liệu chủ của môi trường học tập.

### 2.2. Phân biệt ba dạng thời gian

| Dạng | Ý nghĩa | Ví dụ HR-07 |
|---|---|---|
| Theo lịch | Thời gian được lên kế hoạch phải làm | 184 giờ trong tháng 7 |
| Ghi nhận nghiệp vụ | Làm thực tế, phép, thêm giờ hoặc sai lệch | 176 giờ thường, 8 giờ phép, 4 giờ thêm ban đầu |
| Kết quả đủ điều kiện cho payroll | Dữ liệu đã qua quy tắc, duyệt và mapping cần thiết | Các giờ đã duyệt được tính đúng mức theo đề |

Không lấy thời gian online, số giờ có mặt ở thiết bị hoặc số giờ nhập trên một bảng bất kỳ làm giờ trả lương mặc định. Quy tắc nhận dữ liệu, loại trừ nghỉ giữa ca, làm tròn và xét duyệt phải được xác nhận.

### 2.3. Ghi đầy đủ và ghi sai lệch

Với ghi đầy đủ, người dùng hoặc hệ thống ghi các giờ làm thực tế. Với ghi sai lệch, lịch là cơ sở và người dùng ghi những gì khác lịch. Nếu payroll đã sinh giờ cơ bản từ lịch mà giao diện lại truyền toàn bộ giờ thường như một khoản cộng thêm, có thể trả trùng.

Bởi vậy, trước khi đối chiếu 184 giờ, phải biết hệ đích kỳ vọng nhận:

- Toàn bộ giờ cơ bản.
- Chỉ các khoản sai lệch như phép hoặc thêm giờ.
- Kết quả đã phân loại theo time pay type.
- Số tiền đã tính ở nguồn.
- Hoặc một cấu trúc khác được thiết kế rõ.

Không bắt tất cả kiến trúc phải nhận cùng số dòng. Cần bảo toàn ý nghĩa, số lượng và giá trị sau khi áp dụng đúng mô hình.

## 3. Thiết lập lịch làm việc từ yêu cầu nghiệp vụ

### 3.1. Những quyết định cần có trước cấu hình

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Chu kỳ | Lặp theo tuần, nhiều tuần hay ca khác? |
| Ngày làm | Ngày nào có giờ kế hoạch, ngày nào nghỉ? |
| Giờ làm | Dùng tổng số giờ hay thời điểm bắt đầu/kết thúc? |
| Nghỉ giữa ca | Nghỉ có lương hay không; nằm trong thời lượng nào? |
| Ngày lễ | Lịch nào áp dụng; toàn ngày hay một phần? |
| Ca qua đêm | Ngày quy thuộc và cách tách giờ theo chính sách |
| Hiệu lực | Bắt đầu/kết thúc gán lịch; xử lý thay đổi giữa kỳ |
| Ngoại lệ tạm | Ai thay lịch, phê duyệt và khoảng áp dụng |
| Thông số chuẩn | Giờ tuần, số ngày tuần, tỷ lệ làm việc có nhất quán không? |
| Tích hợp | Hệ nào quyết định lịch, hệ nào nhận bản sao? |

Đây là tập quyết định nghiệp vụ, không phải mọi trường đều có cùng tên trong mọi SAP product. Một “ngày 8 giờ” chưa đủ để dựng ca có clock time nếu không biết giờ vào, ra và nghỉ; không tự bịa 08:00–17:00 cho HR-07.

### 3.2. Ví dụ đối tượng Work Schedule trong SuccessFactors

SAP mô tả các model Simple, Period và Schedule. Với Simple, có thể định nghĩa giờ kế hoạch cho từng ngày trong chu kỳ. Ngày bắt đầu của lịch xác định vị trí ngày 1; đó không phải ngày hire của mỗi nhân viên. [SAP Help — Work Schedule - Simple](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/work-schedule-simple)

Với HR-07, mô hình yêu cầu có thể diễn đạt ở mức nghiệp vụ:

| Ngày trong tuần | Giờ theo lịch |
|---|---:|
| Thứ Hai | 8 |
| Thứ Ba | 8 |
| Thứ Tư | 8 |
| Thứ Năm | 8 |
| Thứ Sáu | 8 |
| Thứ Bảy | 0 |
| Chủ nhật | 0 |
| **Tuần đầy đủ** | **40** |

Khi cấu hình, phải kiểm đúng thứ của ngày khởi đầu chu kỳ; một lịch có dãy 8,8,8,8,8,0,0 nhưng lệch ngày neo có thể làm thứ Bảy thành ngày làm. Kiểm trực tiếp các ngày cụ thể, không chỉ nhìn tổng 40 giờ.

Không dùng 40 × 4 = 160 làm tổng tháng bất kỳ. Tháng có số ngày trong tuần khác nhau; tổng kỳ phải được tính từ lịch ngày có hiệu lực.

### 3.3. Lịch ngày lễ phải phù hợp phạm vi

Ngày lễ có thể thay đổi giờ kế hoạch thông qua lịch và các quy tắc liên quan. SAP có đối tượng xác định planned working time theo holiday category/work pattern trong phạm vi được mô tả. Một holiday không chỉ là ghi chú màu trên lịch. [SAP Help — Defining the Holiday Planned Working Time](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/defining-holiday-planned-working-time?locale=en-US)

HR-07 đã quy định lịch giả lập và tổng 184 giờ. Không thêm ngày nghỉ lễ hoặc chính sách địa phương không có trong đề. Nếu tạo bộ lịch học tập, cần bảo đảm nó cho kết quả đó trong tháng 7/2026.

Ở dự án thực tế, lịch phải được doanh nghiệp xác nhận. Không lấy lịch chuẩn được giao kèm Best Practices rồi coi mọi ngày của mọi nhân viên đã đúng. Địa điểm làm việc, nhóm chính sách và hiệu lực phải được đối chiếu.

### 3.4. Gán lịch và hồ sơ thời gian theo hiệu lực

Trong SuccessFactors, Time Profile, Holiday Calendar, Work Schedule và các trường Time Recording liên quan được gán qua Time Information của nhân viên theo cấu hình. Các đối tượng cần phù hợp với nhau. [SAP Help — Configure Employee](https://help.sap.com/docs/successfactors-employee-central/record-working-time-test-script/adapt-employee-time-information-fields-in-new-hire-record?locale=en-US&state=PRODUCTION&version=2605)

Với mô hình SAP HCM được mô tả trong tài liệu payroll, lịch được gán qua Planned Working Time infotype 0007; dữ liệu lịch và thời gian là cơ sở xử lý liên quan. Đây là đường cấu hình khác với tên đối tượng của SuccessFactors. [SAP Help — Day Processing of Time Data in Payroll](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/1841a2cd3af94cabbc81b44834d2198e/5f92c2531bb9b44ce10000000a174cb4.html)

Kiểm gán tại các ngày:

1. Ngày bắt đầu làm việc.
2. Ngày cuối của khoảng cũ.
3. Ngày đầu của khoảng mới.
4. Ngày sau thay đổi.
5. Cuối kỳ payroll.

Không chỉ xem màn hình hiện tại rồi suy lịch cũ cũng giống. Nếu thay lịch sau khi đã có giao dịch, cần xác định phạm vi tính lại và kết quả bị tác động.

### 3.5. Lịch tạm không được làm mờ lịch sử

Một ngày đổi ca hoặc đổi lịch tạm có thể làm thay đổi giờ kế hoạch. Cần ghi loại thay đổi, thời hạn, người duyệt và cơ sở tính công. Không sửa lịch dùng chung của toàn bộ nhóm chỉ để xử lý một nhân viên trong một ngày.

Trong HR-07, điều chuyển A sang B không có dữ kiện đổi lịch 8 giờ/ngày. Vì vậy giữ lịch theo đề; thay đổi là đơn vị, cost center và người duyệt theo hiệu lực. Không tự giảm/tăng giờ từ 16/07 chỉ vì đổi đơn vị.

## 4. Thiết lập loại nghỉ: đếm, trừ phép và trả lương là ba việc

### 4.1. Một loại nghỉ cần mô tả nhiều chiều

| Thuộc tính nghiệp vụ | Cần xác định |
|---|---|
| Tên và mục đích | Nghỉ thường niên, không lương, nghỉ bù hoặc loại khác |
| Đối tượng áp dụng | Nhóm nhân viên và hiệu lực |
| Đơn vị | Giờ hay ngày; quy đổi theo lịch nào |
| Cách đếm | Ngày làm, ngày lịch, phần ngày và ngoại lệ |
| Trừ phép | Có trừ tài khoản/quota không; chọn tài khoản nào |
| Đủ số dư | Chặn, cảnh báo hay cho âm đến giới hạn được duyệt |
| Trả lương | Có hưởng lương không; xử lý bằng mã nào ở payroll |
| Duyệt | Ai duyệt, điều kiện thay người và bước hủy |
| Xung đột | Chồng với giờ làm, loại nghỉ khác hoặc ngày không làm |
| Hồi tố | Có cho bổ sung/hủy kỳ đã khóa không và qua quy trình nào |

Không gộp “không trừ phép” với “không trả lương”. Một loại nghỉ có thể không dùng tài khoản phép nhưng vẫn được trả theo chính sách. Một loại khác trừ phép nhưng cách định giá cần được payroll xác định riêng.

### 4.2. Employee Time và trạng thái nghỉ

Trong SuccessFactors, yêu cầu nghỉ có Employee Time, time type, ngày và các thuộc tính liên quan. Trạng thái pending, approved, declined hoặc cancelled phụ thuộc giao dịch và cấu hình workflow; không phải tất cả yêu cầu đều bắt đầu bằng pending. [SAP Help — Employee Time](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/employee-time)

Vì vậy, yêu cầu của doanh nghiệp “phải duyệt trước trả lương” phải được chứng minh bằng workflow và điều kiện chuyển payroll, không chỉ nhìn một trường trạng thái. Cũng không dùng trạng thái Employee Time của absence để suy giống hệt trạng thái attendance hoặc toàn bộ time sheet.

### 4.3. Time type, time account type và time account

Trong mô hình SuccessFactors, time account type là mẫu quy định tài khoản phép của người dùng; đơn vị, tạo tài khoản, tích lũy và đặt chỗ là các phần cần cấu hình. Không đồng nhất account type với tài khoản thực tế của một nhân viên. [SAP Help — Time Account Type](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/time-account-type?source=redirect)

Có thể diễn đạt quan hệ để khảo sát:

~~~text
Người thuộc phạm vi chính sách
    → được gán profile và các time type được phép dùng
    → time type cần số dư liên hệ loại tài khoản phù hợp
    → tài khoản của người có kỳ/hiệu lực và các phát sinh
    → yêu cầu nghỉ sử dụng số dư theo quy tắc
~~~

Đây là sơ đồ khái niệm; phải kiểm association và loại đối tượng thực tế. Không tự tạo thủ công nhiều tài khoản để sửa một lỗi gán profile.

SAP có quy trình tạo permanent/recurring time account khi gán profile hoặc chạy account creation calendar theo cấu hình; không khuyến nghị dùng MDF import/OData để thay thế quy trình chuẩn tạo loại tài khoản này. [SAP Help — Creating Time Accounts](https://help.sap.com/docs/successfactors-employee-central/operating-time-management-in-sap-successfactors/creating-time-accounts)

### 4.4. Nếu dùng absence quota trong SAP HCM

Absence Quotas infotype 2006 quản lý hạn mức theo giờ hoặc ngày; validity period và deduction period có thể khác nhau. Không suy tài khoản hết kỳ hiệu lực là chắc chắn hết thời gian được dùng. [SAP Help — Absence Quotas](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/b075d83d642d44c49de87049a4dccc9a/6ec470529197826ae10000000a423f68.html)

Các absence muốn trừ quota cần được liên hệ counting/deduction rules thích hợp. Vì vậy chỉ nhập một absence mà không kiểm quy tắc đếm chưa đủ để xác minh số trừ. [SAP Help — Deducting Absences from Absence Quotas](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7c1ef52f3fea49d1944b266772379e52/cb35e153a217424de10000000a174cb4.html)

Không chuyển các số infotype này thành hướng dẫn cấu hình Time Off của SuccessFactors. Hai mô hình cần được mô tả bằng đúng công cụ và phạm vi triển khai.

### 4.5. Ca ngày 09/07 của HR-07

Theo đề, NV-07 nghỉ **8 giờ phép có lương ngày 09/07**. Lịch ngày đó là 8 giờ, người vẫn thuộc A/CC-A. Số dư phép đầu tháng 16 giờ, cuối tháng 8 giờ.

Hai kiểm tra độc lập:

~~~text
Số dư phép:
16 − 8 = 8 giờ

Tiền cho ngày nghỉ theo ca:
8 × 50.000 = 400.000 đồng
~~~

Số 400.000 nằm trong chi phí 4.400.000 của TS-A, không phải khoản cộng thêm vào 4.400.000. Ngày nghỉ không được đồng thời ghi thêm 8 giờ thường thực làm cho cùng ca.

Không coi 8 giờ phép là overtime. Không loại khỏi toàn bộ giờ trả lương chỉ vì đó không phải giờ thực làm. Cần giữ nhãn “giờ phép có lương” để giải thích cả số dư phép và chi phí.

## 5. Thiết kế quy tắc tích lũy có thể kiểm chứng

### 5.1. Số dư đầu kỳ không tự chứng minh cách tích lũy

HR-07 cho số dư đầu 16 và cuối 8 giờ, không cho tần suất tích lũy, hạn mức năm hoặc quy tắc cấp phép mới. Trong phép tính của ca, không tự cộng thêm một tháng phép hay chuyển đổi số giờ thành một quyền lợi pháp luật.

Muốn triển khai tích lũy thật, cần thêm chính sách đã xác nhận. Còn trong bài, phần này trình bày phương pháp thiết kế và có một ví dụ độc lập được đánh dấu rõ.

### 5.2. Bảng quyết định của một chính sách tích lũy

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Population | Ai đủ điều kiện, ai bị loại và từ ngày nào? |
| Đơn vị | Tích lũy giờ hay ngày? |
| Chu kỳ | Cấp trước, theo tháng, ngày, giờ làm hoặc kỳ khác? |
| Cơ sở | Lịch chuẩn, FTE, giờ ghi nhận, thâm niên hay kết hợp? |
| Ngày bắt đầu | Có thời gian chờ hoặc bắt đầu từ hire không? |
| Kỳ đầu/cuối | Prorate thế nào, lấy ngày nào làm mẫu số? |
| Thay đổi giữa kỳ | Chia khoảng theo ngày hay quy tắc khác? |
| Nghỉ dài hạn | Loại nào ảnh hưởng quyền tích lũy? |
| Làm tròn | Ở mỗi ngày, mỗi kỳ hay sau tổng? Bao nhiêu chữ số? |
| Tính khả dụng | Cấp xong dùng ngay hay phải qua mốc khác? |
| Chuyển kỳ | Giữ lại, giới hạn, hết hạn hoặc chuyển loại thế nào? |
| Điều chỉnh | Ai được duyệt, có lý do và tham chiếu nào? |
| Tính lại | Thay dữ liệu nào khiến cần tính lại; tác động lịch sử ra sao? |

Những câu hỏi này cần câu trả lời nghiệp vụ trước khi viết business rule. Một rule chạy không lỗi có thể vẫn tính sai nếu mẫu số, đơn vị hoặc ngày chốt không đúng yêu cầu.

### 5.3. Phân biệt quy tắc thường kỳ, hire và termination

Trong SuccessFactors, Time Account Type có liên hệ accrual rule và các rule liên quan hire/termination để xử lý kỳ chưa đủ khi cần. Lựa chọn rule phải tránh prorate hai lần cùng một quyền lợi. [SAP Help — Time Account Type: Accrual, Hire and Termination Rules](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/time-account-type?q=Simulating+Accruals)

Ví dụ nghiệp vụ: nếu công thức chính đã nhân số ngày đủ điều kiện chia ngày kỳ, không lại áp thêm một hệ số kỳ đầu có cùng ý nghĩa. Khi test, phải viết phép tính tay cho một người vào giữa kỳ để nhìn thấy ngay việc trừ hai lần.

Nếu dùng quota HCM, có cơ chế tích lũy tự động theo các yêu cầu như cấp cho kỳ hoặc tỷ lệ theo thời gian làm việc. Chọn đúng cấu hình của phương án đó; không gọi một business rule SuccessFactors là payroll schema. [SAP Help — Automatic Accrual of Absence Quotas](https://help.sap.com/docs/HR_RENEWAL_SPV/302f63be282b4e0b8b6daa933357de43/ba34e153a217424de10000000a174cb4.html?version=1.4.G8)

### 5.4. Công thức đối chiếu tài khoản

Ở mức tổng hợp, có thể dùng:

~~~text
Số dư đối chiếu
  = Số dư đầu kỳ
  + Cấp/tích lũy thuộc phạm vi
  + Chuyển vào
  + Điều chỉnh tăng
  − Nghỉ bị trừ
  − Chuyển ra/hết hạn
  − Điều chỉnh giảm
~~~

Đây là công thức kiểm soát, không quy định mọi màn hình dùng cùng số dư khả dụng. Một màn hình có thể tính cả đặt chỗ tương lai, số dự kiến hoặc giới hạn ngày sử dụng. Khi đối chiếu phải ghi ngày đánh giá, trạng thái yêu cầu và những loại phát sinh được bao gồm.

Không cộng cả số entitlement tổng với accrual đã chuyển vào entitlement nếu đó là hai cách phản ánh cùng một quyền lợi. Đọc loại posting và quy tắc chuyển để tránh nhân đôi.

### 5.5. Chạy lại không được cấp phép hai lần

Khi chạy một kỳ tích lũy lần thứ hai, kết quả sau cùng phải đúng một quyền lợi của kỳ theo thiết kế; số dòng kỹ thuật có thể khác do reversal/recalculation. Không chỉ đếm posting để kết luận quyền lợi bị cấp trùng.

Cần kiểm:

1. Khóa nhân viên, account và kỳ được xử lý.
2. Giá trị đã có trước khi chạy.
3. Giá trị mới tính theo đúng đầu vào.
4. Các dòng điều chỉnh hoặc thay thế theo cơ chế hỗ trợ.
5. Số dư ròng và khả năng sử dụng sau chạy.
6. Log, lỗi và người thực hiện.

Không sửa trực tiếp bảng tài khoản để làm số dư bằng đáp án. Nếu lỗi đến từ dữ liệu hire/FTE/lịch, sửa tại nguồn có quyền và dùng quy trình tính lại phù hợp.

### 5.6. Các ca bắt buộc cho rule tích lũy

| Ca | Điều cần chứng minh |
|---|---|
| Đủ cả kỳ | Đúng mức chuẩn |
| Hire đầu kỳ/giữa kỳ | Đúng điều kiện và prorate |
| Nghỉ việc đầu/cuối kỳ | Đúng ngày giới hạn quyền lợi |
| Thay FTE hoặc lịch | Đúng cơ sở và khoảng hiệu lực |
| Nghỉ ảnh hưởng tích lũy | Chỉ loại đã xác định làm thay đổi kết quả |
| Chạy lại cùng dữ liệu | Không cấp thêm quyền lợi ròng |
| Sửa đầu vào hồi tố | Tính lại đúng chênh lệch, có dấu vết |
| Chuyển kỳ/hết hạn | Đúng giới hạn và thời gian được dùng |
| Làm tròn | Đúng thứ tự và phần dư |
| Không đủ điều kiện | Không phát sinh tài khoản/quyền lợi ngoài phạm vi |

Các ca phải được chọn theo chính sách triển khai. Không thêm một chính sách quốc gia bất kỳ vào HR-07 chỉ vì phần mềm có template tương ứng.


## 6. Từ ghi công đến dữ liệu đã duyệt

### 6.1. Định nghĩa thế nào là “đã duyệt”

Không dùng một nhãn Approved để mô tả mọi đối tượng. Một yêu cầu nghỉ, một dòng thêm giờ, toàn bộ time sheet và một bảng đầu vào payroll có thể có các bước duyệt khác nhau.

Cần lập ma trận:

| Đối tượng | Người chịu trách nhiệm | Điều kiện đủ để đi tiếp |
|---|---|---|
| Yêu cầu nghỉ | Vai trò duyệt nghỉ theo thiết kế | Đúng loại, số giờ, lịch, số dư và kết quả workflow |
| Giờ làm trong ca | Vai trò quản lý công | Đúng ngày, đơn vị, không chồng với nghỉ |
| Giờ thêm | Vai trò được duyệt thêm giờ | Đúng ngày, số giờ, loại và quyền phê duyệt |
| Bảng công kỳ | Người chốt thời gian | Đủ phạm vi, không còn lỗi bắt buộc |
| Dữ liệu truyền payroll | Người/vận hành được giao | Đúng phiên bản đã duyệt và phản hồi đích |
| Bảng lương | Người duyệt lương độc lập | Đã đối chiếu đầu vào và kết quả |

Trong HR-07, QL-A và QL-B đã duyệt phần đơn vị mình trước khóa lúc 18:00 ngày 31/07. PAY-LAP không được duyệt bảng hoặc phát hành lệnh chi; PAY-DUYET kiểm tra, kế toán ghi sổ, thủ quỹ lập tệp và người được ủy quyền duyệt chi độc lập.

Phân tách vai trò trên là yêu cầu của ca. Không suy từ một role template SAP rằng đã tự động thực thi toàn bộ yêu cầu nếu chưa kiểm quyền trong môi trường.

### 6.2. Kiểm nghiệm điều kiện loại dữ liệu chưa duyệt

Nếu thiết kế yêu cầu chỉ giờ đủ phê duyệt mới vào payroll, cần thử một bản ghi chưa duyệt trên bản sao. Kiểm xem nó bị giữ ở đâu, cảnh báo ai và có lọt vào kết quả trả lương hay không.

SAP có hướng dẫn riêng cho lọc unapproved single records trong Time Tracking tích hợp third-party payroll, dựa trên cấu hình time valuation phù hợp. Điều này cho thấy cần kiểm cơ chế của đúng phương án, không mặc định mọi kiến trúc tự loại unapproved records giống nhau. [SAP Help — Filtering Out Unapproved Single Records](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/filtering-out-unapproved-single-records?locale=en-US&state=PRODUCTION&version=2611)

Ca HR-07 đã cho đầu vào được duyệt. Không tự trừ 4 giờ thêm ngày 21/07 vì giả định chưa duyệt. Ca kiểm âm là nhánh riêng, không được thay dữ kiện ca chính.

### 6.3. Ngăn chồng giờ trước khi tính tiền

Một ngày kế hoạch 8 giờ có thể được hoàn thành bằng 8 giờ làm hoặc một tổ hợp hợp lệ của giờ làm và nghỉ. Nếu đã có 8 giờ phép cả ngày thì cần kiểm không còn 8 giờ làm thường cùng ca được trả trùng.

Các phép kiểm ở mức nghiệp vụ:

- Thời gian bắt đầu phải trước kết thúc với các điều kiện qua đêm được hỗ trợ.
- Giờ nghỉ giữa ca được xử lý đúng chính sách.
- Không có hai dòng cùng đại diện một khoảng làm việc mà cùng được cộng tiền.
- Giờ thêm được nhận diện theo quy tắc; không tự biến mọi thiếu/thừa so với lịch thành overtime.
- Có thể truy về bản ghi gốc nếu kết quả được tổng hợp.

Không áp một quy tắc chung “không bao giờ có làm và nghỉ cùng ngày”. Nghỉ nửa ngày và làm nửa ngày có thể hợp lệ. Điều cần kiểm là khoảng thời gian và số lượng không bị trùng theo thiết kế.

### 6.4. Chốt đầu vào theo thời điểm và phiên bản

Một bản đối chiếu phải nói rõ đang dùng dữ liệu đến lúc nào. Với HR-07, mốc đầu tiên là **18:00 ngày 31/07/2026**. OT-07 chỉ được xác nhận ngày 05/08 và HR duyệt ngày 06/08, nên chưa nằm trong đầu vào khóa đầu tiên.

Lưu danh sách và phiên bản đã chốt, các dòng còn lỗi bị chặn và những thay đổi sau mốc. Không đưa dữ liệu bổ sung tháng 8 ngược vào ảnh chụp đầu vào tháng 7 rồi kết luận lần chốt cũ đã đầy đủ.

Nếu hệ có recalculation sau chốt, cần phân biệt kết quả được tính lại với bảng đã được phê duyệt và công bố. Cách giữ lịch sử và tạo khoản bổ sung phải theo quy trình được giao.

## 7. Cầu nối time valuation/time evaluation sang payroll

### 7.1. Dữ liệu gốc và kết quả trả lương khác nhau

Một kết quả thời gian trung gian chưa chắc được truyền sang payroll. Tài liệu SAP có ví dụ phân biệt time type group trung gian với time pay type dùng để chuyển payroll. Khi kiểm, cần xác nhận những đầu ra nào thật sự pay-relevant. [SAP Help — Clock Times: Get Base Pay](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/clock-times-time-valuation-13-clt-pos-neg-get-base-pay?locale=en-US&state=PRODUCTION&version=2611)

Quy trình khái niệm:

~~~text
Lịch và dữ liệu thời gian có hiệu lực
    → công/absence đủ điều kiện
    → quy tắc phân loại, đếm và đánh giá thời gian
    → đầu ra pay-relevant
    → mapping đến đầu vào payroll
    → phản hồi và dữ liệu đã ghi tại payroll
    → tính kết quả lương
~~~

Không cộng tất cả dòng trung gian và dòng kết quả vào cùng tổng giờ trả tiền. Một giờ có thể xuất hiện ở nhiều bước tính để giải thích, nhưng chỉ được trả đúng theo công thức cuối.

### 7.2. Ma trận mapping phải có đơn vị và hiệu lực

| Nhóm đầu vào | Cần xác định |
|---|---|
| Giờ thường/cơ bản | Từ lịch hay giờ ghi; mã đích; số lượng và đơn vị |
| Phép có lương | Có giữ lương cơ bản hay tạo dòng riêng; tránh cộng hai lần |
| Nghỉ không lương | Cách giảm kết quả; quy tắc ngày/giờ |
| Thêm giờ | Tổng đơn giá hay phần premium; ngưỡng và hệ số |
| Phụ cấp | Số tiền hay số đơn vị; ngày áp dụng; tính một lần hay lặp |
| Cost assignment | Lấy theo nguồn nào, ngày nào, có override được duyệt không |
| Hủy/thay đổi | Dòng thay thế, reversal hoặc delta theo giao diện |
| Phản hồi | Kỹ thuật đã nhận và nghiệp vụ đã áp dụng |

Trong P2P time data replication của SAP, tài liệu có report kiểm time pay type với wage type đích, bao gồm hiệu lực và tính được phép ở đầu vào liên quan. Đây là ví dụ công cụ kiểm mapping, không phải chỉ dẫn rằng mọi loại thời gian của mọi kiến trúc đều vào infotype 2010. [SAP Help — Checking Time Pay Types and Wage Types Configuration](https://help.sap.com/docs/successfactors-employee-central-payroll/implementing-point-to-point-time-data-replication/checking-time-pay-types-and-wage-types-configuration)

Không dùng cùng nhãn “OT” ở nguồn và đích làm bằng chứng đơn giá đúng. Một bên có thể mang nghĩa trả trọn giờ, bên kia chỉ mang nghĩa premium cộng trên giờ cơ bản.

### 7.3. Trường hợp HR-07: đơn giá thêm giờ là giá trọn

Dữ kiện HR-07 quy định **75.000 đồng/giờ thêm đã duyệt, trả trọn**, ngoài giờ thường.

Do đó, 4 giờ thêm ban đầu:

~~~text
4 × 75.000 = 300.000 đồng
~~~

Không thêm 4 × 50.000 vào 300.000. Không lấy 75.000 như riêng tiền premium rồi cộng một mức cơ bản nữa. Cũng không áp một tỷ lệ pháp luật suy từ 75.000/50.000; đây là mức kiểm thử đã cho.

Nếu hệ đích dùng mô hình base + premium, cấu hình phải tạo tổng đúng 75.000 cho mỗi giờ trong ca và chứng minh không trả thêm một giờ cơ bản ngoài dự kiến. Nếu hệ nhận đơn giá trọn, chỉ dùng đúng cấu trúc đó. Bài không chỉ định wage type kỹ thuật.

### 7.4. So sánh trước và sau truyền

Một bảng đối chiếu nên có:

| Khóa | Nhân viên | Ngày gốc | Loại | Số lượng | Đơn vị | Cost center | Duyệt/phiên bản | Kết quả đích |
|---|---|---|---|---:|---|---|---|---|
| Tham chiếu nguồn | NV-07 | Ngày làm/nghỉ | Phân loại đã chốt | Theo nguồn | Giờ hoặc VND | Theo hiệu lực | Có bằng chứng | Đã ghi hoặc lỗi |

TS-A và TS-B của ca là bảng tổng hợp. Các ngày chi tiết khác ngoài 09/07, 14/07 và 21/07 chưa được cho hết trong đề; khi thực hành cần dùng bảng công giả lập chi tiết của môi trường, không bịa thời điểm vào/ra rồi coi như chứng cứ gốc.

Kiểm cả tổng số lượng và giá trị theo loại. Tổng giờ đúng nhưng mã loại sai vẫn có thể làm sai tiền. Tổng tiền đúng nhưng ngày/cost center sai vẫn có thể làm sai trách nhiệm chi phí.

### 7.5. Thông điệp đã nhận chưa đủ

Các lớp cần kiểm gồm:

1. Dữ liệu nguồn đã đạt điều kiện nghiệp vụ.
2. Kết quả được chọn và biến đổi đúng.
3. Hệ đích nhận được thông điệp.
4. Hệ đích ghi đúng đối tượng, ngày, số lượng và mã.
5. Payroll chọn và dùng đúng trong kỳ/lần xử lý.
6. Bước khóa/chốt chỉ được thực hiện khi đủ điều kiện.

Nếu chỉ thấy HTTP success hoặc biên nhận file, chưa đủ để nói “công đã vào lương đúng”. Cần truy đến bản ghi đích và kết quả áp dụng thực tế trong phạm vi được phép xem.

## 8. HR-07: chuẩn bị dữ liệu và kiểm lịch tháng 7

### 8.1. Dữ kiện nhân sự và trách nhiệm

NV-07 vào làm ngày **01/07/2026**, quyết định **TD-07**, mã đăng nhập **U-07**. Hai đơn vị A/B thuộc công ty NS01.

DC-07 được duyệt ngày **13/07**, có hiệu lực từ **00:00 ngày 16/07**:

| Phân công | Từ ngày | Đến hết ngày | Đơn vị | Cost center | Duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Một nhân viên có hai bản ghi phân công. Nhập lại TD-07 hoặc DC-07 cùng mã/nội dung không làm tăng số nhân viên. Bài này dùng dữ kiện đó để bảo đảm giờ của hai khoảng vẫn liên hệ cùng NV-07.

Quyền theo ngày và quyền xử lý lịch sử là hai việc cần phân biệt. QL-A duyệt phần A theo quy trình ca; sau điều chuyển, không được sửa hồ sơ hiện tại của NV-07 chỉ vì từng quản lý người đó.

### 8.2. Tính giờ theo lịch tại từng khoảng

Tháng 7/2026 trong lịch giả lập thứ Hai–thứ Sáu có 23 ngày làm việc, 8 giờ/ngày. Có thể kiểm bằng các khối ngày:

| Khoảng ngày làm trong tháng | Giờ thuộc A | Giờ thuộc B | Tổng giờ theo lịch |
|---|---:|---:|---:|
| 01/07–03/07 | 24 | 0 | 24 |
| 06/07–10/07 | 40 | 0 | 40 |
| 13/07–17/07 | 24 | 16 | 40 |
| 20/07–24/07 | 0 | 40 | 40 |
| 27/07–31/07 | 0 | 40 | 40 |
| **Tổng** | **88** | **96** | **184** |

Trong tuần 13–17/07, ba ngày 13, 14, 15 thuộc A; hai ngày 16, 17 thuộc B. Ngày 13 duyệt điều chuyển không chuyển ba ngày đó sang B.

Hai phép kiểm:

~~~text
Khoảng A: 11 ngày × 8 = 88 giờ theo lịch
Khoảng B: 12 ngày × 8 = 96 giờ theo lịch
Cả tháng: 88 + 96 = 184 giờ
~~~

Không prorate tháng bằng tỷ lệ 15/31 và 16/31 cho ca này. Đề tính theo số giờ, lịch ngày làm và dữ liệu đã duyệt; số ngày lịch không thay cho giờ theo lịch.

### 8.3. Phép có lương và giờ trong ca

Ngày 09/07 có 8 giờ phép. Vì vậy:

| Khoảng | Giờ theo lịch | Thực làm trong ca | Phép có lương | Sai lệch cần giải thích |
|---|---:|---:|---:|---:|
| A | 88 | 80 | 8 | 0 |
| B | 96 | 96 | 0 | 0 |
| **Tổng** | **184** | **176** | **8** | **0** |

Đây là đối chiếu giờ theo lịch, không bao gồm làm thêm. 176 thấp hơn 184 là đúng theo dữ kiện, không phải thiếu chấm công 8 giờ.

Nếu nguồn hiện 184 giờ thường cộng thêm 8 giờ phép cho cùng lịch, kiểm nguy cơ trả trùng 8 giờ. Nếu payroll chỉ nhận 176 và không có cơ chế trả 8 giờ phép, kiểm nguy cơ thiếu 400.000 đồng trong ca.

### 8.4. Giờ thêm ban đầu

Bốn giờ thêm của B diễn ra **ngày 21/07** và đã được QL-B duyệt trong đầu vào khóa đầu tiên. Nó nằm ngoài giờ thường.

| Loại | A | B | Tổng |
|---|---:|---:|---:|
| Thực làm trong ca | 80 | 96 | 176 |
| Phép có lương | 8 | 0 | 8 |
| Giờ thêm đã duyệt ban đầu | 0 | 4 | 4 |

Không dùng 176 + 8 + 4 = 188 để thay giờ theo lịch 184. 188 là tổng số lượng ba nhóm giờ có trả tiền trong phép đối chiếu ban đầu, với **hai mức giá khác nhau**. Không nhân toàn bộ 188 với 50.000.

### 8.5. Kiểm số dư phép của ca

Sổ đối chiếu giản lược cho phạm vi đã cho:

| Nội dung | Tăng | Giảm | Số dư |
|---|---:|---:|---:|
| Số dư đầu tháng theo đề | 16 | 0 | 16 |
| Phép có lương 09/07 | 0 | 8 | 8 |
| **Cuối tháng theo đề** | | | **8** |

Không bổ sung một phát sinh tích lũy tháng 7. Đề không cung cấp chính sách để tính khoản đó. Số dư 16 có thể được nạp theo dữ liệu học tập bằng cơ chế được hỗ trợ; không mô tả nó là tự động tích lũy từ một công thức chưa được cho.

Cũng không biến OT-07 hoặc 4 giờ thêm B thành phép bù. Theo ca, làm thêm được trả tiền; không có dữ kiện cộng vào tài khoản nghỉ.

## 9. HR-07: đối chiếu đầu vào lương đầu tiên

### 9.1. Mốc chốt và dữ liệu đã duyệt

Đầu vào lúc **18:00 ngày 31/07/2026**:

| Bảng công | Trung tâm | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp một lần |
|---|---|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 |

Mức tiền theo đề:

| Thành phần | Cách tính |
|---|---|
| Giờ thường | 50.000 đồng/giờ |
| Giờ phép có lương | 50.000 đồng/giờ |
| Giờ thêm đã duyệt | 75.000 đồng/giờ, giá trọn |
| Phụ cấp | Một lần 200.000 cho B |
| Các khoản khác | Không có trong ca |

QL-A và QL-B đã duyệt phần của mình trước khi khóa. PAY-LAP lập dữ liệu nhưng không tự duyệt bảng hoặc phát hành lệnh chi.

### 9.2. Tính mong đợi theo từng loại

| Khoản | CC-A | CC-B | Tổng VND |
|---|---:|---:|---:|
| Giờ thường × 50.000 | 4.000.000 | 4.800.000 | 8.800.000 |
| Phép có lương × 50.000 | 400.000 | 0 | 400.000 |
| Thêm giờ × 75.000 | 0 | 300.000 | 300.000 |
| Phụ cấp một lần | 0 | 200.000 | 200.000 |
| **Tổng** | **4.400.000** | **5.300.000** | **9.700.000** |

Công thức kiểm tổng:

~~~text
176 × 50.000
+ 8 × 50.000
+ 4 × 75.000
+ 200.000
= 8.800.000 + 400.000 + 300.000 + 200.000
= 9.700.000 đồng
~~~

Hoặc gộp hai loại cùng mức giá:

~~~text
184 × 50.000 + 4 × 75.000 + 200.000 = 9.700.000
~~~

Cách gộp chỉ phù hợp phép tính của ca. Vẫn cần giữ phân loại 176 thường/8 phép để kiểm số dư nghỉ và tránh mất dấu vết.

### 9.3. Đối chiếu đến chứng từ chi phí

| Ngày | Chứng từ | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |

Bằng chứng SAP Functional cần nối:

~~~text
Lịch A 88 giờ → 80 thường + 8 phép
    → TS-A được duyệt
    → đầu vào lương đúng loại và đơn vị
    → 4.400.000 CC-A
    → JL-07-A

Lịch B 96 giờ → 96 thường; thêm 4 giờ ngoài lịch
    → TS-B được duyệt + phụ cấp một lần
    → đầu vào lương đúng loại và đơn vị
    → 5.300.000 CC-B
    → JL-07-B
~~~

Không kết luận đạt chỉ vì tổng công ty 9.700.000. Nếu toàn bộ vào CC-A, thiếu phân bổ đúng 5.300.000 sang CC-B dù tổng không đổi.

### 9.4. Tạm ứng và thanh toán không làm đổi công

Ngày 10/07 có ADV-07 1.000.000, và OFF-07 cấn trừ vào lương phải trả ngày 31/07. L-07 ghi chi phí 9.700.000; sau cấn trừ còn phải trả 8.700.000, tạm ứng bằng 0.

Khoản tạm ứng:

- Không phải số giờ hoặc loại nghỉ.
- Không làm giảm chi phí 9.700.000 trong ca.
- Không được dùng để điều chỉnh chênh lệch do thiếu giờ phép hoặc overtime.
- Chỉ giải thích cầu nối từ nghĩa vụ lương đến số tiền còn chi.

Tệp CHI-07 có một dòng NV-07. Biên nhận tệp chưa đủ để tất toán; đối chiếu khi có BK-07 ngày 03/08 theo dữ kiện. Bài tập trung đầu vào thời gian, nên không mở rộng thêm quy trình ngân hàng ngoài các chứng từ đã cho.

### 9.5. Lỗi giá trọn và premium dễ tạo sai số

Nếu người cấu hình trả thêm mức cơ bản 50.000 cho 4 giờ ngoài 75.000 đã cho, chi phí sẽ thừa:

~~~text
4 × 50.000 = 200.000 đồng
~~~

Nếu coi 75.000 chỉ là mức 50% rồi dùng 25.000 cho mỗi giờ, chi phí sẽ thiếu:

~~~text
4 × (75.000 − 25.000) = 200.000 đồng
~~~

Đây là hai nhánh lỗi độc lập, không cộng với nhau. Cần kiểm ý nghĩa của mã trả lương trước khi sửa số lượng công. Bốn giờ nguồn có thể hoàn toàn đúng mà số tiền vẫn sai do cấu trúc định giá.

## 10. HR-07: lỗi MAP-07 và điều kiện sẵn sàng payroll

### 10.1. Không thay dữ liệu đúng bằng giá trị tạm

Trong nhánh lỗi, hệ đích chưa có CC-B khi nhận DC-07. Ca yêu cầu ghi **MAP-07**, chặn chốt lương NV-07 và không tự gán toàn bộ tháng về CC-A.

Đây là lỗi phụ thuộc danh mục hoặc mapping cần được xử lý đúng. Nó không biến 96 giờ B thành giờ A và không cho phép đổi ngày hiệu lực DC-07.

### 10.2. Chuỗi xử lý đã được ca quy định

1. Ghi MAP-07 với NV-07, DC-07, dữ liệu nguồn và lỗi đích.
2. Giữ chặn chốt lương cho hồ sơ.
3. Đồng bộ CC-B vào hệ đích và kiểm đúng mã/phạm vi/hiệu lực.
4. Gửi bù DC-07, chạy lại theo quy trình được hỗ trợ.
5. Đối chiếu khoảng A đến hết 15/07, khoảng B từ 16/07.
6. Kiểm một nhân viên, không có bản phân công lặp.
7. HR và kế toán ký xác nhận.
8. Chỉ sau đủ điều kiện mới bỏ chặn.

Không bỏ chặn vì một file công đã truyền thành công trong khi DC-07 vẫn lỗi. Đầu vào thời gian chỉ sẵn sàng khi có thể gắn vào đúng người và trách nhiệm theo ngày.

### 10.3. Ma trận sẵn sàng trước chốt

| Điều kiện | Mong đợi cho NV-07 |
|---|---|
| Định danh | Một nhân viên, liên hệ đúng khóa ở các hệ |
| Phân công | Hai khoảng ngày đúng, không hở/chồng |
| Lịch | 88 giờ A + 96 giờ B = 184 |
| Nghỉ | 8 giờ phép 09/07, số dư cuối 8 |
| Công | 176 giờ thường, không chồng phép |
| Thêm giờ ban đầu | 4 giờ 21/07 B đã duyệt |
| Phụ cấp | 200.000 một lần cho B |
| Mapping | Đúng đơn vị, loại, giá trọn và CC |
| Ngoại lệ | MAP-07 đã xử lý, có xác nhận trước bỏ chặn |
| Đối chiếu tiền | CC-A 4.400.000; CC-B 5.300.000 |

Nếu thiếu một điều kiện ảnh hưởng kết quả, giữ ngoại lệ ở trạng thái cần xử lý. Không ghi PASS chỉ vì người vận hành muốn đủ bảng để khóa.


## 11. Hồi tố và tính lại sau khi đã khóa

### 11.1. Phân biệt thay lịch, sửa công và bổ sung muộn

| Thay đổi | Cần xác định trước khi xử lý |
|---|---|
| Đổi lịch tương lai | Ngày bắt đầu, dữ liệu đã ghi trước và phạm vi tính lại |
| Sửa lịch có hiệu lực quá khứ | Những ngày, absence, accrual và payroll có thể bị tác động |
| Hủy hoặc sửa nghỉ | Số dư được phục hồi/điều chỉnh và tác động lương |
| Bổ sung công đã bỏ sót | Ngày thực hiện gốc, người duyệt và kỳ xử lý bổ sung |
| Đổi cost center hồi tố | Trách nhiệm theo ngày và cách sửa kết quả đã ghi |
| Sửa rule | Phiên bản, population và mốc tính lại được phép |

Trong SuccessFactors, thay các Time Information được gán trên Job Information có thể kích hoạt recalculation; thay nội dung bên trong một đối tượng không phải lúc nào cũng có hành vi giống thay đối tượng được gán. Phải xem trigger và cấu hình cụ thể, không giả định bấm Save sẽ tính lại mọi lịch sử. [SAP Help — How Recalculation is Triggered](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/how-recalculation-is-triggered)

Recalculation thời gian chưa tự chứng minh payroll đã nhận và xử lý lại. Cần kiểm các bước tiếp theo, giới hạn ngày tính lại và phản hồi của hệ nhận trong phương án đã triển khai.

### 11.2. HR-07: OT-07 thuộc ngày làm việc cũ

Ngày **05/08**, QL-A xác nhận phiếu **OT-07** bị bỏ sót: 2 giờ thêm của **14/07**. HR duyệt bổ sung ngày **06/08** qua quy trình hồi tố.

| Thời điểm | Ý nghĩa |
|---|---|
| 14/07 | Ngày thực hiện công việc, thuộc A/CC-A |
| 05/08 | Ngày QL-A xác nhận phiếu bị bỏ sót |
| 06/08 | Ngày HR duyệt bổ sung và xử lý chênh lệch theo ca |
| 07/08 | Ngày có BK-RET-07 thanh toán khoản bổ sung |

Không lấy đơn vị hiện tại B tại ngày 06/08 để chuyển khoản công 14/07 sang CC-B. Không thay ngày làm việc thành ngày duyệt chỉ để phù hợp hồ sơ hiện tại.

QL-A xác nhận dữ kiện lịch sử qua quy trình hồi tố; không được cấp lại quyền quản lý hồ sơ hiện tại của NV-07. Phân biệt quyền xác nhận lịch sử với quyền sửa thông tin hiện hành.

### 11.3. Giữ bản đã khóa và tính đúng phần chênh

Theo đề, giữ nguyên **L-07**. Bảng **RET-07** chỉ ghi:

~~~text
2 giờ × 75.000 = 150.000 đồng
Cost center: CC-A
Ngày làm việc gốc: 14/07
Kỳ ghi bổ sung theo ca: tháng 8
~~~

Không chạy một khoản bổ sung bằng toàn bộ 9.850.000 rồi cộng lên 9.700.000 đã ghi. Không trả lại phụ cấp 200.000 một lần của B. Không thêm 2 giờ vào TS-B vì nhân viên đang ở B.

Một hệ payroll có thể lưu các kết quả tính lại/phiên bản theo cơ chế riêng. Yêu cầu ca là bảo toàn L-07 đã khóa và ghi đúng **chênh lệch 150.000** trong luồng RET-07; không diễn giải thành lệnh sửa trực tiếp kết quả payroll hoặc bảng dữ liệu.

### 11.4. Đối chiếu trước và sau bổ sung

| Thành phần | L-07 đầu tiên | Chênh RET-07 | Phạm vi sau bổ sung |
|---|---:|---:|---:|
| Giờ thường trong ca | 176 | 0 | 176 |
| Giờ phép có lương | 8 | 0 | 8 |
| Giờ thêm A | 0 | 2 | 2 |
| Giờ thêm B | 4 | 0 | 4 |
| Phụ cấp một lần B | 200.000 | 0 | 200.000 |
| Chi phí CC-A | 4.400.000 | 150.000 | 4.550.000 |
| Chi phí CC-B | 5.300.000 | 0 | 5.300.000 |
| **Tổng chi phí** | **9.700.000** | **150.000** | **9.850.000** |

Giờ theo lịch vẫn **184**. Tổng overtime được chấp thuận trong phạm vi đã cho sau hồi tố là **6 giờ**, nhưng các giờ đó nằm ngoài giờ theo lịch. Không sửa work schedule thành 190 giờ để khớp tổng số lượng các loại giờ có trả tiền.

### 11.5. Chứng từ và hai cách xem thời gian

| Chứng từ | Ngày | Tác động theo ca |
|---|---|---|
| JL-RET-07 | 06/08 | Nợ chi phí CC-A/Có lương phải trả 150.000 |
| BK-RET-07 | 07/08 | Nợ lương phải trả/Có tiền gửi 150.000 |

Báo cáo theo kỳ ghi sổ:

~~~text
Tháng 7: 9.700.000
Tháng 8:   150.000
Tổng:    9.850.000
~~~

Báo cáo theo tháng làm việc sau hồi tố:

~~~text
CC-A: 4.550.000
CC-B: 5.300.000
Tổng: 9.850.000
~~~

Hai cách nhìn trên cùng phạm vi đều là 9.850.000. Không cộng hai báo cáo với nhau. Chỉ xét các chứng từ đã cho; không thêm payroll thường kỳ tháng 8.

Tổng hai tệp lương là 8.850.000; cộng tạm ứng 1.000.000 đã chi thì tiền ra là 9.850.000. Sau 07/08, cả tạm ứng và lương phải trả bằng 0 theo đề. Đó là hậu kiểm tài chính, không thay lịch hoặc giờ gốc.

### 11.6. Phát lại không được tạo khoản thứ hai

Ca yêu cầu phát lại OT-07 và thông báo BK-RET-07 không sinh thêm bảng, chi phí hoặc khoản chi. Khi thử:

1. Ghi kết quả RET-07 và các chứng từ đã tồn tại.
2. Phát lại đúng tham chiếu, cùng nội dung qua đường được phép.
3. Kiểm hệ nhận nhận ra sự kiện đã xử lý.
4. Kiểm không có RET thứ hai tính thêm 150.000.
5. Kiểm chi phí và thanh toán không tăng.
6. Lưu phản hồi, thời điểm và phép đối chiếu trước/sau.

Không chỉ nhìn số lượng thông báo. Có thể có nhiều log cho cùng một sự kiện hợp lệ; điều cần bảo toàn là tác động nghiệp vụ ròng đúng một lần.

## 12. Ví dụ tích lũy độc lập ACC-EX

### 12.1. Giả định riêng, không cộng vào HR-07

Ví dụ này chỉ để luyện thiết kế rule, **không phải chính sách của NS01 hoặc quyền lợi theo pháp luật**. Không dùng kết quả của ACC-EX để thay số dư 16→8 giờ của HR-07.

Chính sách giả định:

- Một kỳ học tập có đúng 30 ngày lịch.
- Mức tích lũy đủ kỳ cho người FTE 1,0 là 8 giờ.
- Chỉ ngày còn quan hệ việc làm hợp lệ được tính.
- Prorate theo ngày lịch có hiệu lực, gồm cả ngày đầu và cuối.
- FTE được áp dụng theo từng khoảng ngày.
- Chỉ làm tròn kết quả cuối kỳ đến 2 chữ số thập phân theo quy tắc thông thường.
- Đầu kỳ tài khoản có 0 giờ; không có chuyển kỳ, giới hạn, hết hạn hoặc điều chỉnh ngoài đề.
- Giờ được cấp sau tính toán có thể được sử dụng theo giả định ví dụ.

Những dữ kiện này tạo một đặc tả đủ để tính tay. Chưa đủ để khẳng định một cấu hình sản phẩm đã được thực hiện.

### 12.2. Công thức nghiệp vụ

~~~text
Tích lũy trước làm tròn
    = 8 × Tổng theo các khoảng (số ngày đủ điều kiện / 30 × FTE)

Tích lũy được ghi nhận
    = làm tròn một lần đến 2 chữ số
~~~

Nếu nhân viên không đủ điều kiện một ngày thì ngày đó không góp phần trong tổng. Nếu thay FTE, chia khoảng theo hiệu lực thay vì lấy FTE hiện tại cho cả kỳ.

### 12.3. Các kết quả chuẩn

| Ca độc lập | Dữ kiện | Tích lũy mong đợi |
|---|---|---:|
| ACC-1 | Làm đủ ngày 1–30, FTE 1,0 | 8,00 giờ |
| ACC-2 | Hire ngày 16, làm ngày 16–30, FTE 1,0 | 4,00 giờ |
| ACC-3 | Đủ kỳ; ngày 1–15 FTE 1,0, ngày 16–30 FTE 0,5 | 6,00 giờ |
| ACC-4 | Hire ngày 11, làm ngày 11–30, FTE 1,0 | 5,33 giờ |
| ACC-5 | Không thuộc population chính sách | Không phát sinh tích lũy theo chính sách này |

Phép tính:

~~~text
ACC-2: 8 × 15/30 = 4,00

ACC-3: 8 × (15/30 × 1,0 + 15/30 × 0,5)
     = 8 × 0,75
     = 6,00

ACC-4: 8 × 20/30 = 5,333333...
     → 5,33 giờ
~~~

ACC-1 đến ACC-5 là các ca tách biệt. Không cộng 4,00 và 6,00 cho một người nếu không có dữ kiện người đó nhận cả hai quyền lợi.

### 12.4. Kiểm sử dụng và tính lại

Lấy riêng ACC-2: sau cấp 4,00 giờ, nhân viên dùng 2,00 giờ đã đủ điều kiện. Số dư mong đợi là **2,00 giờ**.

Sau đó, trong nhánh sửa dữ liệu của cùng người, ngày hire được xác nhận lại từ 16 thành 11. Theo chính sách giả định, quyền lợi đúng phải là 5,33 giờ. Không cấp thêm toàn bộ 5,33 trên 4,00 đã có.

~~~text
Quyền lợi cũ: 4,00
Quyền lợi mới: 5,33
Chênh ròng: 1,33

Số dư sau tính lại và giữ lần dùng 2,00:
5,33 − 2,00 = 3,33 giờ
~~~

Cách lưu posting tính lại tùy sản phẩm. Mục tiêu kiểm là quyền lợi ròng 5,33 và số dư 3,33, có dấu vết lý do sửa. Nếu chạy lại cùng dữ liệu, không tăng tiếp 1,33.

### 12.5. Kiểm làm tròn có thể làm lộ rule sai

Nếu làm tròn mức mỗi ngày 8/30 thành 0,27 rồi nhân 30, kết quả đủ kỳ sẽ là 8,10, khác yêu cầu 8,00. Vì vậy thứ tự làm tròn là một phần nghiệp vụ của rule, không phải chi tiết trình bày.

Khi triển khai, cần ghi rõ:

- Làm tròn ở mức ngày, khoảng hay kỳ.
- Số chữ số được lưu và hiển thị.
- Phần dư được giữ hoặc xử lý thế nào.
- Quy tắc cho chênh lệch âm nếu tính lại giảm quyền lợi.
- Kiểm cả số trước làm tròn và số đã ghi nhận.

Không sửa một posting chênh lệch bằng tay chỉ để che công thức làm tròn sai lặp lại mỗi kỳ.

## 13. Bài thực hành và phần tự đối chiếu

### 13.1. Đề A: lịch, phép và công HR-07

Dùng đúng dữ kiện HR-07, trả lời trước khi xem đáp án:

1. Vì sao tháng 7 có 184 giờ theo lịch nhưng chỉ 176 giờ thường thực làm trong ca?
2. Tính giờ theo lịch của A và B. Có dùng 15/31 để chia toàn bộ lương tháng không?
3. Ngày 09/07 thuộc đơn vị nào, trừ phép bao nhiêu và tính tiền bao nhiêu?
4. Bốn giờ thêm ngày 21/07 có nằm trong 184 giờ không? Giá trị của chúng là bao nhiêu?
5. Tính chi phí TS-A, TS-B và L-07.
6. Một đầu vào ghi 184 giờ thường cộng 8 giờ phép có lương. So với ca đúng, rủi ro tiền thừa là bao nhiêu nếu cùng trả 50.000/giờ?
7. Một mapping trả 4 giờ thêm bằng 75.000 rồi cộng thêm cơ bản 50.000/giờ. Cần sửa lớp nào trước tiên?
8. Hệ đích thiếu CC-B. Có được chuyển 96 giờ thường B và 4 giờ thêm B về A để chốt không?
9. Sau đồng bộ CC-B, điều kiện nào phải được kiểm trước bỏ chặn?
10. Tại sao không thể dùng số tiền trả 8.700.000 để kết luận công tháng 7 chỉ có giá trị 8.700.000?

Không thêm accrual vào sổ phép HR-07. Ca chỉ cho số dư đầu 16 và cuối 8.

### 13.2. Tự đối chiếu Đề A

**Câu 1:** 184 = 176 giờ thường thực làm trong ca + 8 giờ phép có lương. Chênh lệch 8 đã được giải thích bằng nghỉ 09/07, không phải công chưa nhập.

**Câu 2:** A có 11 ngày × 8 = 88 giờ; B có 12 ngày × 8 = 96 giờ. Không dùng 15/31 vì ca tính theo giờ và lịch ngày làm đã cho.

**Câu 3:** A/CC-A. Trừ 8 giờ phép, số dư 16−8=8. Tiền 8×50.000=400.000, đã nằm trong TS-A.

**Câu 4:** Ngoài giờ thường và ngoài tổng lịch 184. Giá trị là 4×75.000=300.000. Không cộng thêm cơ bản.

**Câu 5:** TS-A=(80+8)×50.000=4.400.000. TS-B=96×50.000+4×75.000+200.000=5.300.000. L-07=9.700.000.

**Câu 6:** Thừa 8 giờ cơ bản, tương ứng 400.000 đồng nếu thực sự cùng được payroll trả. Cần kiểm cấu trúc gốc và cơ chế tính, không chỉ xóa một con số trong bảng kết quả.

**Câu 7:** Kiểm ý nghĩa mapping và cấu trúc wage type/định giá. Nếu nguồn 4 giờ đúng, không giảm số giờ để bù lỗi trả trùng tiền.

**Câu 8:** Không. Ghi MAP-07, chặn chốt NV-07. Giữ nguồn DC-07 đúng, đồng bộ CC-B và xử lý lại.

**Câu 9:** Hai khoảng không hở/chồng, đúng cost center, không tăng người, dữ liệu công/mapping đúng và HR cùng kế toán ký xác nhận. Biên nhận truyền chưa đủ.

**Câu 10:** Chi phí là 9.700.000, còn phải trả sau cấn trừ tạm ứng 1.000.000 là 8.700.000. Tạm ứng không làm giảm giờ hoặc chi phí.

### 13.3. Đề B: bổ sung muộn OT-07

Vẫn dùng HR-07, không sửa L-07:

1. Ngày gốc, ngày xác nhận và ngày HR duyệt OT-07 là những ngày nào?
2. Vì sao QL-A có thể xác nhận công lịch sử mà không được sửa hồ sơ hiện tại?
3. Tính giá trị RET-07 và xác định cost center.
4. Sau hồi tố, tổng overtime trong phạm vi là bao nhiêu? Lịch tháng 7 có đổi không?
5. Tính chi phí theo tháng làm việc và theo kỳ ghi sổ.
6. Phát lại OT-07 cần kiểm những gì?
7. Thông báo BK-RET-07 được gửi lại có được tạo một khoản chi 150.000 thứ hai không?

### 13.4. Tự đối chiếu Đề B

**Câu 1:** Ngày gốc 14/07; QL-A xác nhận ngày 05/08; HR duyệt ngày 06/08. Thanh toán BK-RET-07 ngày 07/08 là mốc khác.

**Câu 2:** Quy trình hồi tố cho phép xác nhận dữ kiện lịch sử theo phạm vi. Nó không trả lại trách nhiệm quản lý hiện tại; từ 16/07 nhân viên thuộc B theo DC-07.

**Câu 3:** 2×75.000=150.000 về CC-A. RET-07 chỉ chứa phần chênh; không trả lại toàn bộ L-07.

**Câu 4:** 2 giờ A + 4 giờ B = 6 giờ overtime. Lịch vẫn 184; giờ thường vẫn 176 và phép có lương 8 theo dữ kiện.

**Câu 5:** Theo tháng làm việc: CC-A 4.550.000, CC-B 5.300.000, tổng 9.850.000. Theo kỳ ghi sổ: tháng 7 là 9.700.000; tháng 8 thêm 150.000; tổng 9.850.000. Không thêm lương thường kỳ tháng 8.

**Câu 6:** Kiểm cùng tham chiếu và nội dung được nhận diện đã xử lý, không có RET/chi phí/thanh toán thêm; giữ log và đối chiếu trước/sau.

**Câu 7:** Không. Theo ca, gửi lại thông báo không tạo tác động nghiệp vụ thứ hai.

### 13.5. Đề C: tích lũy độc lập

Dùng chính sách ACC-EX, không cộng vào HR-07:

1. Nhân viên FTE 1,0 hire ngày 16 của kỳ 30 ngày, được cấp bao nhiêu?
2. Người đủ kỳ nhưng nửa sau FTE 0,5 được cấp bao nhiêu?
3. Người ACC-2 dùng 2 giờ, sau đó ngày hire được sửa thành 11. Quyền lợi mới, chênh lệch ròng và số dư là bao nhiêu?
4. Nếu chạy lại cùng đầu vào, số dư 3,33 có được tăng nữa không?
5. Vì sao làm tròn 8/30 mỗi ngày thành 0,27 trái với giả định?

### 13.6. Tự đối chiếu Đề C

1. 8×15/30=4,00 giờ.
2. 8×(15/30×1+15/30×0,5)=6,00 giờ.
3. Quyền lợi mới 5,33; chênh 1,33; số dư 5,33−2=3,33 giờ.
4. Không. Chạy lại không tạo thêm quyền lợi ròng.
5. Nó cho đủ kỳ 8,10 thay vì 8,00; chính sách yêu cầu làm tròn một lần cuối kỳ.

Nếu chưa chạy SAP, những số này chỉ được ghi ở cột “mong đợi”. Cột “quan sát” phải để chưa thực hiện.

## 14. Khoanh vùng sai lệch bằng bằng chứng

| Hiện tượng | Hướng kiểm tra trước tiên |
|---|---|
| Tổng lịch khác 184 | Ngày neo chu kỳ, lịch ngày lễ, gán lịch, hiệu lực và bộ lọc kỳ |
| A/B có tổng lịch sai | Mốc 16/07, phân công chồng/hở, tính ngày biên |
| Số dư phép không về 8 | Đơn vị, posting nghỉ, tài khoản được trừ, trạng thái và phát sinh ngoài phạm vi |
| Phép 09/07 bị tính thêm vào giờ thường | Chồng lịch/giao dịch, cơ chế sinh base và mapping |
| Có 4 giờ thêm nhưng tiền sai | Giá trọn/premium, rate, unit, wage type và dòng cơ bản khác |
| Tổng tiền đúng nhưng cost center sai | Ngày gốc, phân công và mapping trách nhiệm |
| Có duyệt nhưng payroll không nhận | Đầu ra pay-relevant, lịch truyền, phạm vi chọn, mapping và phản hồi đích |
| Công chưa duyệt vẫn được trả | Quy tắc điều kiện trước valuation/replication/payroll theo phương án |
| Chạy lại làm tăng phép/giờ | Khóa kỳ, cơ chế recalculation/retry và posting ròng |
| RET-07 ghi CC-B | Dùng nhầm phân công hiện tại thay ngày 14/07 |
| Hệ đích thiếu CC-B | MAP-07 và danh mục/phụ thuộc, không sửa nguồn đúng |
| Không sửa được kỳ khóa | Kiểm quy trình hồi tố, không mở quyền sửa trực tiếp để né kiểm soát |

Một hiện tượng có thể có nhiều nguyên nhân. “Có thể do mapping” chỉ là giả thuyết; kết luận cần chỉ rõ dòng nguồn, giá trị được truyền và kết quả đích.

### 14.1. Đừng sửa số lượng để bù một lỗi định giá

Nếu 4 giờ overtime nguồn đúng mà payroll thừa 200.000, đổi số giờ thành 2,4 để ép số tiền về 300.000 sẽ phá dữ liệu công. Nếu cost center sai, sửa giá tiền cũng không làm trách nhiệm đúng.

Trình tự điều tra nên là:

~~~text
Xác nhận phạm vi và dữ kiện
    → lịch, loại và số lượng
    → trạng thái/phiên bản đã duyệt
    → ngày và tổ chức
    → mapping và công thức
    → bản ghi payroll
    → kết quả tiền và hạch toán
~~~

Chỉ sửa ở nguồn hoặc lớp gây sai, dùng quy trình được phép và kiểm lại phạm vi ảnh hưởng.

### 14.2. Kiểm quyền theo đúng nhiệm vụ

Trong HR-07, ngày 15/07 U-07 nhập yêu cầu cho A; từ 16/07 nhập cho B, không tiếp tục ghi cho A. QL-B duyệt công B; QL-A không sửa hồ sơ hiện tại. Kiểm cả quyền kế thừa nhóm cũ trên bản sao và thử bằng phiên mới sau thu hồi.

Nhánh Fiori riêng có INC-07: 08:10 ngày 16/07 U-07 thấy ứng dụng nhưng thao tác cho B bị từ chối vì vai trò mới thiếu phạm vi B. Sau phê duyệt/chỉnh đúng, 09:00 phiên mới phải cho B thành công và A vẫn bị từ chối.

Đó là lỗi quyền của nhánh riêng; không sửa lịch, giờ công hoặc tạo user mới để vượt qua. Quyền xem HR không tự chứng minh quyền ghi trên ứng dụng nghiệp vụ.

## 15. Hồ sơ cấu hình và nghiệm thu

### 15.1. Nội dung cần bàn giao

| Hồ sơ | Nội dung tối thiểu |
|---|---|
| Lịch | Chu kỳ, ngày neo, giờ, ngày nghỉ/lễ, effective date và population |
| Loại nghỉ | Đơn vị, counting, quota/account, workflow và tác động payroll |
| Tích lũy | Công thức, đủ điều kiện, prorate, làm tròn, carryover và tính lại |
| Gán nhân viên | Profile/lịch/tài khoản và các khoảng có hiệu lực |
| Duyệt/chốt | Vai trò, phạm vi, mốc khóa và xử lý bổ sung |
| Mapping payroll | Loại đầu vào, đơn vị, ý nghĩa rate, ngày, cost assignment |
| Vận hành lỗi | Monitor/log, người sửa, gửi lại và điều kiện bỏ chặn |
| Kiểm chứng | Kết quả mong đợi, quan sát, chứng từ và chênh lệch |

Không dùng chỉ một ảnh cấu hình làm bằng chứng đầu vào lương đúng. Cần có giao dịch mẫu đi qua đầy đủ đường liên quan.

### 15.2. Bộ bằng chứng tối thiểu cho HR-07

- Lịch tháng 7 của NV-07 cho 88 giờ A và 96 giờ B.
- Hai khoảng phân công theo DC-07, không hở/chồng.
- Nghỉ 09/07: 8 giờ, số dư 16→8 và thuộc CC-A.
- TS-A/TS-B cùng kết quả duyệt trước 18:00 ngày 31/07.
- Dữ liệu payroll giữ 176 giờ thường, 8 phép, 4 thêm B và phụ cấp 200.000 một lần.
- Cầu nối chi phí CC-A 4.400.000 và CC-B 5.300.000 đến JL-07-A/B.
- MAP-07 trước/sau đồng bộ CC-B, gửi bù và xác nhận HR/kế toán.
- OT-07 có ngày gốc 14/07, duyệt 06/08, RET-07 chênh 150.000 về CC-A.
- Thử phát lại không tạo thêm khoản; các bảng đã khóa được bảo toàn theo ca.
- Kết quả thử quyền trong phạm vi ứng dụng thực tế, có người thực hiện và thời gian.

Dữ liệu 9 nhân viên nền A và 7 người nền B trong HR-07 chỉ dùng phép đếm nhân sự. Không đưa họ vào bảng công/lương NV-07. Nhánh TV-07 ngày 01/09 được thử riêng trên bản sao, không tính thêm lương hoặc accrual ngoài dữ kiện.

### 15.3. Mẫu ghi một ca kiểm

~~~text
Mã ca và phạm vi:
Sản phẩm/release và luồng thời gian–payroll:
Nhân viên/khóa giả lập:
Ngày đánh giá và kỳ:
Lịch/profile/rule có hiệu lực:
Dữ liệu giao dịch:
Trạng thái/phiên bản đã duyệt:
Kết quả mong đợi về giờ:
Kết quả mong đợi về phép:
Kết quả mong đợi về tiền và cost center:
Kết quả quan sát tại nguồn:
Kết quả quan sát tại payroll:
Bằng chứng/log/chứng từ:
Sai lệch đã xác nhận:
Hướng xử lý và người phụ trách:
Kết quả thử lại:
~~~

Không đánh dấu ca đạt nếu kết quả chỉ đúng tổng tiền nhưng sai số dư phép, ngày gốc hoặc trung tâm chi phí. Cũng không coi đúng số dư phép là đủ nếu giờ nghỉ vẫn bị trả trùng.

Mỗi đầu vào lương cần giải thích được **nó đến từ lịch và giao dịch nào, đã qua điều kiện duyệt nào, mang ý nghĩa giờ/tiền gì và thuộc trách nhiệm theo ngày nào**. Với HR-07, bốn con số 184 giờ lịch, 176 giờ thường, 8 giờ phép và 4 giờ thêm ban đầu phải được giữ đúng ý nghĩa trước khi nói đến tổng 9.700.000 đồng.
