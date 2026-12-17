# Quản lý thay đổi cấu hình trong khi nhiều nhóm đang kiểm thử

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao thay đổi cấu hình giữa chu kỳ kiểm thử có thể làm mất tính lặp lại của kết quả và gây ảnh hưởng chéo giữa các nhóm.
2. Thiết lập baseline cấu hình cho từng môi trường và từng vòng kiểm thử.
3. Tiếp nhận, phân loại, đánh giá ảnh hưởng và phê duyệt change request trước khi thay đổi.
4. Điều phối nhiều nhóm dùng chung môi trường, dữ liệu và cấu hình; xác định owner, lịch thay đổi, vùng ảnh hưởng và thời gian khóa.
5. Quản lý phiên bản, phụ thuộc, gói cấu hình, promotion giữa môi trường và khả năng rollback.
6. Xác định test bị ảnh hưởng, kiểm thử hồi quy, cập nhật bằng chứng và quyết định chạy lại.
7. Thiết lập tiêu chí go/no-go và hồ sơ kiểm toán để bảo đảm kết quả kiểm thử có thể giải thích và tái lập.

Bài thuộc chương **Chiến lược kiểm thử** của module **ERP_IMPLEMENTATION**. Trong dự án ERP, nhiều nhóm thường kiểm thử đồng thời các luồng mua hàng, bán hàng, kho, tài chính, nhân sự, tích hợp và báo cáo. Các nhóm có thể dùng chung một môi trường hoặc phụ thuộc cùng một bộ cấu hình như tài khoản kế toán, thuế, hạn mức, workflow phê duyệt, sơ đồ kho, bảng giá, mapping tích hợp và phân quyền. Nếu một nhóm thay đổi cấu hình mà không thông báo, nhóm khác có thể nhận kết quả khác với lúc bắt đầu test. Khi đó, lỗi có thể đến từ phần mềm, dữ liệu, cấu hình vừa thay đổi hoặc cách chạy test; nhóm dự án không còn biết kết quả nào đáng tin cậy.

Quản lý thay đổi cấu hình trong thời gian kiểm thử phải bảo vệ ba điều: **biết chính xác cấu hình nào đang được kiểm thử, biết ai thay đổi điều gì và vì sao, biết những test nào cần chạy lại**. Mục tiêu không phải đóng băng mọi thay đổi, mà là cho phép thay đổi có kiểm soát mà không làm mất dấu baseline và bằng chứng.

## 1. Cấu hình ERP và tác động tới kết quả kiểm thử

### 1.1. Cấu hình là gì?

Cấu hình là các tham số, quy tắc, danh mục điều khiển và thiết lập vận hành quyết định cách ERP xử lý nghiệp vụ. Tùy giải pháp, cấu hình có thể gồm:

- Cấu trúc tổ chức: pháp nhân, đơn vị kinh doanh, kho, địa điểm và trung tâm chi phí.
- Tài chính: hệ thống tài khoản, kỳ kế toán, loại chứng từ, quy tắc hạch toán và tiền tệ.
- Mua hàng: nhóm mua, điều khoản, dung sai, chiến lược phê duyệt và quy tắc nhận hàng.
- Bán hàng: bảng giá, thuế, hạn mức tín dụng, điều kiện giao hàng và workflow đơn bán.
- Kho: loại kho, vị trí, đơn vị tính, chiến lược xuất/nhập và trạng thái chất lượng.
- Quyền truy cập: role, phạm vi dữ liệu, SoD và hạn mức phê duyệt.
- Tích hợp: endpoint, mapping mã, quy tắc chuyển trạng thái và lịch đồng bộ.
- Báo cáo: định nghĩa KPI, mapping dimension, lịch refresh và bộ lọc.
- Workflow: điều kiện định tuyến, người duyệt, thứ tự và ngưỡng giá trị.

Không phải mọi thay đổi đều là thay đổi cấu hình. Sửa mã nguồn, sửa dữ liệu kiểm thử, cập nhật master data và thay đổi cấu hình là các loại thay đổi khác nhau; chúng có thể dùng chung quy trình quản lý nhưng cần phân loại và bằng chứng riêng.

### 1.2. Vì sao cấu hình làm thay đổi kết quả?

Một test case chỉ có ý nghĩa khi điều kiện chạy được kiểm soát. Kết quả phụ thuộc ít nhất vào:

- Phiên bản phần mềm/build.
- Phiên bản cấu hình.
- Dữ liệu đầu vào và trạng thái dữ liệu trước khi chạy.
- Người dùng/role và phạm vi tổ chức.
- Tích hợp và dữ liệu từ hệ thống ngoài.
- Thời điểm chạy, lịch job và trạng thái môi trường.

Ví dụ, test mua hàng đã PASS khi PO dưới 100 triệu đồng đi qua trưởng bộ phận. Nếu cấu hình workflow đổi ngưỡng lên 150 triệu giữa ngày, cùng test data 120 triệu sẽ đi qua tuyến duyệt khác. Kết quả khác không nhất thiết là lỗi code; điều kiện cấu hình đã thay đổi.

### 1.3. Phân biệt các loại thay đổi

| Loại thay đổi | Ví dụ | Rủi ro kiểm thử |
|---|---|---|
| Cấu hình nghiệp vụ | Ngưỡng duyệt PO, dung sai nhận hàng | Thay đổi nhánh xử lý và kết quả nghiệp vụ |
| Cấu hình tổ chức | Thêm kho hoặc pháp nhân | Thay đổi phạm vi dữ liệu và phân quyền |
| Cấu hình tài chính | Mapping tài khoản, thuế, kỳ kế toán | Sai bút toán, báo cáo và đối soát |
| Cấu hình tích hợp | Mapping trạng thái hoặc endpoint | Thông điệp bị từ chối, lặp hoặc chuyển sai |
| Cấu hình bảo mật | Role, field permission, SoD | Lộ dữ liệu hoặc chặn người dùng hợp lệ |
| Master/reference data | Mã hàng, nhà cung cấp, điều khoản | Test không còn dùng cùng dữ liệu nền |
| Dữ liệu giao dịch kiểm thử | PO, invoice, receipt mẫu | Có thể làm test sau không còn độc lập |
| Thay đổi phần mềm | Build, patch, extension | Cần quản lý release và regression tương ứng |

Mỗi yêu cầu phải ghi rõ loại thay đổi và đối tượng bị tác động. Không dùng một nhãn chung “đã cập nhật hệ thống” cho tất cả.

## 2. Thiết lập baseline cấu hình

### 2.1. Baseline là gì?

Baseline là bộ cấu hình đã được chốt, nhận diện bằng phiên bản hoặc mã snapshot, dùng làm căn cứ để chạy một vòng kiểm thử. Baseline không chỉ là bản xuất cấu hình; nó phải cho biết môi trường, build, thời điểm, trạng thái phê duyệt và các phụ thuộc liên quan.

Một baseline tối thiểu nên ghi:

- Mã baseline và phiên bản.
- Môi trường: DEV, SIT, UAT, pre-production hoặc môi trường khác.
- Build/release phần mềm.
- Danh sách gói cấu hình và phiên bản.
- Master/reference data version hoặc snapshot ID.
- Mapping tích hợp và phiên bản API.
- Role/permission baseline.
- Test data set và trạng thái khởi tạo.
- Thời điểm chốt, người tạo và người phê duyệt.
- Danh sách change request đã nằm trong baseline.

### 2.2. Baseline theo môi trường

| Môi trường | Mục đích | Cách kiểm soát cấu hình |
|---|---|---|
| DEV | Phát triển và thử thay đổi sớm | Có thể thay đổi thường xuyên, phải ghi version và không dùng làm bằng chứng UAT |
| SIT | Kiểm thử tích hợp liên phân hệ | Baseline dùng chung, thay đổi theo change request và lịch triển khai |
| UAT | Người dùng nghiệp vụ xác nhận quy trình | Baseline ổn định, thay đổi có phê duyệt và đánh giá chạy lại |
| Pre-production | Diễn tập cutover và xác nhận gần production | Cấu hình phải khớp release dự kiến; hạn chế thay đổi |
| Production | Vận hành thật | Theo quy trình change/release chính thức và kiểm soát truy cập đặc quyền |

Không mặc nhiên sao chép cấu hình từ môi trường này sang môi trường khác mà không kiểm tra khác biệt về endpoint, tài khoản kỹ thuật, dữ liệu, chứng thư và tham số riêng của môi trường.

### 2.3. Chụp và so sánh baseline

Trước mỗi vòng SIT/UAT:

1. Xuất hoặc ghi nhận các đối tượng cấu hình nằm trong phạm vi.
2. Lưu phiên bản/build và các gói cấu hình.
3. Ghi lại master data và test data set liên quan.
4. Tạo mã baseline, checksum hoặc snapshot reference nếu công cụ hỗ trợ.
5. Owner cấu hình xác nhận nội dung.
6. Test Manager công bố baseline và thời điểm có hiệu lực.

Khi có thay đổi, so sánh trạng thái mới với baseline để xác định chính xác đối tượng, trường, giá trị cũ và giá trị mới. Nếu nền tảng không hỗ trợ diff tự động, dùng manifest hoặc bảng đối chiếu có người kiểm tra.

### 2.4. Baseline của test run

Mỗi lần chạy test cần tham chiếu baseline cụ thể. Kết quả test nên lưu:

- Test case ID và version.
- Test run ID.
- Baseline/config version.
- Build/release.
- Data set và reset ID.
- Người thực hiện và thời điểm.
- Kết quả, log, ảnh hoặc chứng từ sinh ra.

Nếu cấu hình thay đổi sau khi test chạy, kết quả cũ vẫn thuộc baseline cũ. Không sửa nhãn kết quả thành PASS trên baseline mới nếu chưa chạy lại.

## 3. Quy trình yêu cầu thay đổi cấu hình

### 3.1. Tạo change request

Mọi thay đổi cấu hình trong môi trường kiểm thử dùng chung phải có yêu cầu được ghi nhận. Change request tối thiểu gồm:

| Trường | Nội dung |
|---|---|
| Change ID | Mã duy nhất |
| Người yêu cầu | Người/nhóm đề nghị |
| Owner cấu hình | Người chịu trách nhiệm đối tượng cấu hình |
| Môi trường | DEV/SIT/UAT/pre-production |
| Đối tượng | Module, bảng, tham số, workflow hoặc mapping |
| Giá trị hiện tại | Trạng thái trước thay đổi |
| Giá trị đề xuất | Trạng thái sau thay đổi |
| Lý do | Defect, yêu cầu nghiệp vụ, dữ liệu sai hoặc chuẩn bị test |
| Mức ưu tiên | Khẩn cấp, cao, bình thường |
| Phạm vi ảnh hưởng | Nhóm, quy trình, test case, tích hợp, báo cáo |
| Phụ thuộc | Thay đổi khác cần đi trước/sau |
| Kế hoạch test | Smoke, regression, retest và owner |
| Kế hoạch triển khai/rollback | Thời gian, người thực hiện, cách phục hồi |
| Phê duyệt | Process Owner, Configuration Owner, Test Manager và vai trò liên quan |

Yêu cầu “đổi tham số để test chạy được” không đủ thông tin. Người yêu cầu phải nêu test case, dữ liệu, kết quả mong đợi và lý do cấu hình hiện tại không đáp ứng.

### 3.2. Phân loại thay đổi theo rủi ro

| Mức | Đặc điểm | Cách xử lý |
|---|---|---|
| Thấp | Chỉ ảnh hưởng một nhóm, không đổi logic dùng chung hoặc dữ liệu nhạy cảm | Owner cấu hình duyệt; thông báo nhóm liên quan |
| Trung bình | Ảnh hưởng nhiều test case hoặc một quy trình liên phân hệ | Đánh giá tác động, Test Manager và Process Owner duyệt |
| Cao | Ảnh hưởng tài chính, quyền, workflow, tích hợp hoặc nhiều nhóm | CAB/nhóm kiểm soát thay đổi duyệt; có regression và rollback |
| Khẩn cấp | Cần sửa để khôi phục môi trường hoặc xử lý blocker nghiêm trọng | Quy trình emergency change, phê duyệt tối thiểu theo chính sách và hậu kiểm bắt buộc |

Không dùng mức “khẩn cấp” để bỏ qua lịch hoặc thiếu hồ sơ. Sau khi xử lý sự cố, phải hoàn thiện change record, bằng chứng và đánh giá hồi quy.

### 3.3. Đánh giá ảnh hưởng (impact assessment)

Trước khi duyệt, xác định:

- Nhóm nào đang dùng đối tượng cấu hình?
- Quy trình nào đọc hoặc ghi đối tượng đó?
- Test case nào đã PASS/FAIL hoặc đang chạy phụ thuộc?
- Dữ liệu kiểm thử nào có thể bị thay đổi hoặc mất hiệu lực?
- Báo cáo, tích hợp, phân quyền hoặc hạch toán nào chịu ảnh hưởng?
- Có thay đổi phụ thuộc cần triển khai trước không?
- Có cần reset dữ liệu hoặc chạy lại test từ đầu không?
- Thay đổi có thể đảo ngược không và thời gian phục hồi là bao lâu?

Impact assessment phải chỉ ra test case bị ảnh hưởng bằng ID hoặc nhóm có căn cứ. Không chỉ ghi chung “cần regression toàn hệ thống” nếu chưa đánh giá phạm vi; cũng không thu hẹp regression chỉ để tiết kiệm thời gian khi thay đổi có ảnh hưởng rộng.

### 3.4. Phê duyệt trước khi triển khai

Một luồng chuẩn:

1. Người yêu cầu tạo change request.
2. Configuration Owner xác nhận đối tượng và tính khả thi.
3. Process Owner đánh giá tác động nghiệp vụ.
4. Test Lead/Manager xác định test bị ảnh hưởng và cửa sổ triển khai.
5. Integration, Security hoặc Finance tham gia nếu thay đổi thuộc phạm vi của họ.
6. Người có thẩm quyền duyệt mức rủi ro và kế hoạch rollback.
7. Environment Owner đặt lịch và thông báo các nhóm.
8. Người được phân quyền thực hiện, kiểm tra và ghi lại version mới.

Người thay đổi không nên tự phê duyệt thay đổi có rủi ro cao của chính mình. Tách người yêu cầu, người duyệt và người triển khai theo khả năng của tổ chức.

## 4. Điều phối nhiều nhóm trên môi trường dùng chung

### 4.1. Lập bản đồ sở hữu cấu hình

Một đối tượng cấu hình dùng chung cần có owner rõ:

| Đối tượng | Owner nghiệp vụ gợi ý | Nhóm chịu ảnh hưởng thường gặp |
|---|---|---|
| Hệ thống tài khoản và mapping GL | Finance/Chief Accountant | AP, AR, GL, mua hàng, kho, báo cáo |
| Workflow phê duyệt PO | Procurement Owner | Mua hàng, ngân sách, AP, kiểm soát nội bộ |
| Quy tắc nhận hàng/dung sai | Warehouse/Procurement Owner | Mua hàng, kho, AP, GR/IR |
| Bảng giá và điều kiện bán | Sales/Commercial Owner | Sales, kho, AR, báo cáo doanh thu |
| Role và phạm vi dữ liệu | Security/Data Owner | Tất cả nhóm nghiệp vụ và kiểm toán |
| Mapping tích hợp | Integration Owner | Đối tác, sales, procurement, finance |
| Kỳ kế toán và loại chứng từ | Finance Owner | Tất cả phân hệ ghi sổ |

Owner không nhất thiết là người trực tiếp cấu hình. Owner chịu trách nhiệm về ý nghĩa và phê duyệt nghiệp vụ; Configuration Specialist thực hiện thay đổi kỹ thuật.

### 4.2. Lịch thay đổi và cửa sổ bảo trì

Môi trường dùng chung cần lịch thay đổi công khai:

- Thời gian bắt đầu/kết thúc.
- Môi trường và đối tượng bị tác động.
- Nhóm đang chạy test phải tạm dừng hoặc chuyển sang test khác.
- Người thực hiện và người kiểm tra sau thay đổi.
- Thời điểm baseline mới có hiệu lực.
- Thời điểm các nhóm được phép tiếp tục.

Không triển khai cấu hình giữa lúc nhóm khác đang chạy test end-to-end nếu chưa đánh giá ảnh hưởng và thông báo. Nếu thay đổi không thể tránh, đánh dấu test run đang chạy là interrupted/invalidated theo quy tắc, không coi kết quả dở dang là PASS.

### 4.3. Lock, lease và vùng sở hữu

Với cấu hình có thể bị sửa đồng thời:

- Dùng quyền chỉnh sửa theo owner hoặc nhóm được giao.
- Đặt lock/lease có thời hạn khi thực hiện thay đổi.
- Ghi người đang giữ lock, đối tượng, thời điểm và mục đích.
- Không giữ lock vô thời hạn; có cơ chế hết hạn và bàn giao.
- Dùng version check để từ chối ghi đè nếu cấu hình đã đổi sau khi người sửa tải bản cũ.
- Nếu nền tảng không hỗ trợ lock, dùng lịch thay đổi và xác nhận thủ công trước/sau.

Lock ngăn sửa đồng thời nhưng không thay thế impact assessment. Một thay đổi đã được lock và triển khai vẫn có thể ảnh hưởng đến nhóm khác.

### 4.4. Phân vùng môi trường khi có thể

Nếu nguồn lực cho phép, tách môi trường hoặc tenant theo nhóm cho các thử nghiệm cấu hình có rủi ro cao. Tuy nhiên, cần có một môi trường tích hợp chung để kiểm tra liên phân hệ và một baseline chuẩn cho UAT. Môi trường riêng không thay thế kiểm thử tích hợp cuối cùng.

Khi phải dùng chung:

- Chia lịch test theo domain và cửa sổ.
- Dùng namespace hoặc dữ liệu riêng nếu nền tảng hỗ trợ.
- Tránh dùng chung một chứng từ test cho nhiều nhóm.
- Gắn owner và test run ID cho dữ liệu tạo ra.
- Có quy trình reset và làm sạch sau mỗi đợt.

### 4.5. Ma trận tương tác nhóm

| Nhóm thay đổi | Nhóm phải được hỏi/được thông báo | Ví dụ tác động |
|---|---|---|
| Finance đổi mapping GL | AP, AR, Procurement, Warehouse, Reporting | Bút toán và đối soát thay đổi |
| Procurement đổi workflow PO | Finance, Warehouse, Budget Owner | Tuyến duyệt và thời điểm cam kết thay đổi |
| Warehouse đổi dung sai nhận | Procurement, AP, Integration | Receipt và match hóa đơn thay đổi |
| Security đổi role | Nhóm người dùng, Test Lead, Audit | Test có thể bị chặn hoặc lộ dữ liệu |
| Integration đổi mapping trạng thái | Source Owner, ERP Process Owner, Reporting | Trạng thái giao dịch và báo cáo thay đổi |

## 5. Quản lý phiên bản và gói cấu hình

### 5.1. Versioning

Mỗi lần thay đổi phải tạo phiên bản hoặc mã nhận diện mới. Một version record nên chứa:

- Change ID liên quan.
- Mã đối tượng và phiên bản trước/sau.
- Giá trị thay đổi hoặc diff.
- Người thực hiện, người duyệt và thời điểm.
- Môi trường áp dụng.
- Gói/transport/release ID.
- Test evidence và baseline mới.

Không dùng tên như “latest”, “final2” hoặc “new config” làm phiên bản chính thức. Dùng mã tăng dần hoặc quy tắc đặt tên ổn định để có thể so sánh và truy vết.

### 5.2. Dependency và thứ tự triển khai

Một gói cấu hình có thể phụ thuộc:

- Pháp nhân hoặc đơn vị đã được tạo.
- Tài khoản GL và kỳ kế toán.
- Nhà cung cấp/khách hàng/hàng hóa.
- Role và người duyệt.
- Mapping tích hợp.
- Workflow và hạn mức.

Lập dependency graph hoặc danh sách thứ tự triển khai. Không đưa workflow tham chiếu role chưa tồn tại; không chạy mapping tài khoản trước khi tài khoản đích được xác nhận. Nếu gói phụ thuộc thất bại, dừng các gói sau có liên quan và đánh giá trạng thái môi trường.

### 5.3. Gói cấu hình và promotion

Quy trình promotion tham khảo:

**DEV → SIT → UAT → Pre-production → Production.**

Ở mỗi bước:

1. Đóng gói thay đổi đã duyệt.
2. Kiểm tra version, dependency và checksum/manifest nếu có.
3. Xác nhận môi trường đích và tham số riêng của môi trường.
4. Triển khai theo cửa sổ được duyệt.
5. Chạy smoke test và regression theo impact assessment.
6. So sánh trạng thái sau triển khai với gói đã duyệt.
7. Cập nhật baseline và thông báo nhóm.

Không sửa trực tiếp cấu hình ở UAT hoặc production mà không có change record và dấu vết đồng bộ về nguồn quản lý. Nếu nền tảng bắt buộc thao tác thủ công, phải ghi lại đầy đủ thao tác và đối chiếu sau đó.

### 5.4. Khác biệt giữa môi trường

Một số cấu hình có chủ đích khác nhau:

- Endpoint sandbox và endpoint thật.
- Tài khoản kỹ thuật và chứng thư.
- Email/test notification.
- Dữ liệu master và tham số bảo mật.
- Lịch job, giới hạn tải và kết nối.

Quản lý khác biệt bằng danh sách tham số môi trường (environment-specific parameters). Không sao chép credential hoặc endpoint thật sang SIT/UAT; không để cấu hình thử nghiệm ghi giao dịch vào hệ thống thật.

## 6. Kiểm thử sau thay đổi và quản lý regression

### 6.1. Chọn phạm vi regression

Regression cần dựa trên:

- Đối tượng cấu hình được thay đổi.
- Quy trình đọc/ghi đối tượng đó.
- Quan hệ phụ thuộc trực tiếp và gián tiếp.
- Mức độ rủi ro nghiệp vụ/tài chính/bảo mật.
- Test case từng PASS/FAIL có sử dụng đối tượng.
- Tích hợp, báo cáo và quyền liên quan.

Có thể chia:

- **Smoke test:** xác nhận môi trường và luồng cơ bản hoạt động sau thay đổi.
- **Targeted regression:** kiểm tra test case bị tác động trực tiếp.
- **Cross-functional regression:** kiểm tra quy trình liên phân hệ.
- **Full regression:** áp dụng khi thay đổi rộng, nền tảng lõi hoặc không thể khoanh vùng tin cậy.

### 6.2. Ví dụ impact assessment cho ngưỡng duyệt PO

Giả định cấu hình hiện tại chuyển PO trên 100 triệu đồng lên Giám đốc mua hàng. Change request CR-017 đề nghị đổi ngưỡng thành 150 triệu đồng:

| Test case | Giá trị PO | Kết quả theo baseline cũ | Kết quả theo cấu hình mới |
|---|---:|---|---|
| PO-APR-01 | 80 triệu | Trưởng bộ phận duyệt | Trưởng bộ phận duyệt |
| PO-APR-02 | 120 triệu | Giám đốc mua hàng duyệt | Trưởng bộ phận duyệt |
| PO-APR-03 | 160 triệu | Giám đốc mua hàng duyệt | Giám đốc mua hàng duyệt |

Test PO-APR-02 chịu tác động trực tiếp và phải chạy lại. PO-APR-01/03 có thể nằm trong targeted regression để xác nhận biên ngưỡng; các luồng PO → receipt → AP cần được đánh giá nếu workflow thay đổi ảnh hưởng trạng thái hoặc quyền.

Các số 100/150 triệu và ba test ID là ví dụ giả định cho bài học, không phải quy tắc chung của ERP.

### 6.3. Retest khác regression

- **Retest:** chạy lại test đã FAIL sau khi sửa đúng lỗi đó để xác nhận lỗi được khắc phục.
- **Regression:** chạy các test liên quan để xác nhận thay đổi không làm hỏng chức năng vốn đã hoạt động.
- **Smoke test:** kiểm tra nhanh các chức năng trọng yếu sau khi triển khai gói.

Một change request có thể cần cả ba. Không dùng retest của một lỗi làm bằng chứng rằng toàn bộ vùng ảnh hưởng đã an toàn.

### 6.4. Khi nào kết quả test cũ mất hiệu lực?

Đánh dấu cần đánh giá lại hoặc invalidated khi:

- Baseline cấu hình của đối tượng test đã thay đổi.
- Build phần mềm thay đổi có ảnh hưởng.
- Test data bị sửa/reset hoặc dùng bởi nhóm khác.
- Role hoặc phạm vi dữ liệu của người chạy test thay đổi.
- Mapping tích hợp hoặc endpoint thay đổi.
- Test run bị gián đoạn trong lúc môi trường thay đổi.

Không xóa kết quả cũ. Giữ lịch sử, baseline cũ, lý do invalidation và liên kết đến test run mới.

## 7. Rollback và phục hồi môi trường

### 7.1. Kế hoạch rollback trước khi thay đổi

Change request phải xác định:

- Trạng thái trước thay đổi có thể phục hồi bằng cách nào.
- Có bản export/snapshot hoặc gói cấu hình trước đó không.
- Phụ thuộc nào phải rollback cùng nhau.
- Có dữ liệu giao dịch phát sinh trong thời gian cấu hình mới có hiệu lực không.
- Ai quyết định rollback và ai thực hiện.
- Smoke/regression nào phải chạy sau rollback.
- Thời gian phục hồi mục tiêu.

Rollback cấu hình không nhất thiết hoàn tác giao dịch đã phát sinh. Ví dụ workflow đã thay đổi khiến một PO được duyệt; đổi workflow về giá trị cũ không tự động thu hồi phê duyệt đó. Cần xử lý riêng trạng thái nghiệp vụ theo quyền và quy trình.

### 7.2. Điều kiện kích hoạt rollback

Có thể kích hoạt khi:

- Cấu hình mới làm sai hạch toán hoặc tính thuế.
- Workflow phê duyệt bỏ qua cấp kiểm soát.
- Quyền truy cập gây lộ dữ liệu hoặc cho phép thao tác trái phép.
- Tích hợp tạo giao dịch trùng/sai trạng thái trên diện rộng.
- Smoke/regression trọng yếu thất bại và không thể khắc phục trong cửa sổ.
- Môi trường không thể tiếp tục kiểm thử một cách tin cậy.

Quyết định rollback phải ghi rõ phạm vi và người phê duyệt. Không rollback chỉ vì một test không liên quan thất bại mà chưa phân tích nguyên nhân.

### 7.3. Sau rollback

1. Xác nhận cấu hình trở về version mục tiêu.
2. So sánh diff với baseline trước thay đổi.
3. Kiểm tra phụ thuộc và dữ liệu phát sinh trong khoảng thời gian thay đổi.
4. Chạy smoke test.
5. Chạy targeted regression cho vùng bị tác động.
6. Cập nhật change record và baseline hiện hành.
7. Thông báo các nhóm được phép tiếp tục.

## 8. Quản lý lỗi và bằng chứng khi cấu hình thay đổi

### 8.1. Phân biệt lỗi ứng dụng, lỗi cấu hình và lỗi dữ liệu

Khi test thất bại, ghi nhận:

- Build và baseline đang chạy.
- Giá trị cấu hình liên quan.
- Test data và trạng thái trước khi chạy.
- Người dùng/role và phạm vi tổ chức.
- Request/response tích hợp nếu có.
- Log, chứng từ sinh ra và thời điểm.
- Change request gần nhất có liên quan.

Không kết luận “lỗi hệ thống” chỉ từ thông báo sai. Lỗi có thể do cấu hình không đúng baseline, dữ liệu không hợp lệ hoặc thay đổi vừa triển khai.

### 8.2. Defect lifecycle

Một vòng đời lỗi tham khảo:

**New → Triaged → Assigned → Fixed/Configured → Ready for Retest → Retest Passed/Failed → Regression → Closed.**

Nếu nguyên nhân là cấu hình, liên kết defect với change request. Nếu thay đổi cấu hình tạo ra lỗi ở nhóm khác, mở defect liên quan và liên kết cùng change ID để thấy phạm vi ảnh hưởng.

### 8.3. Bằng chứng cần lưu

- Baseline trước và sau.
- Change request và impact assessment.
- Phê duyệt và lịch triển khai.
- Gói cấu hình/manifest và version.
- Log triển khai, diff và kết quả xác minh.
- Danh sách test bị ảnh hưởng.
- Test run, kết quả smoke/retest/regression.
- Defect phát sinh và quyết định xử lý.
- Biên bản rollback nếu có.
- Xác nhận của Environment Owner và Test Manager.

## 9. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Business/Process Owner** | Xác nhận ý nghĩa nghiệp vụ, tác động và kết quả mong đợi |
| **Configuration Owner** | Quản lý baseline, version, nội dung cấu hình và tính đúng đắn |
| **Configuration Specialist** | Thực hiện thay đổi theo gói và change request đã duyệt |
| **Test Manager** | Điều phối lịch test, baseline, impact assessment và regression |
| **Test Lead** | Lập danh sách test bị ảnh hưởng, phân công và xác nhận bằng chứng |
| **Environment Owner** | Quản lý lịch, quyền, lock, refresh và tình trạng môi trường |
| **Integration Owner** | Đánh giá endpoint, mapping, message flow và test tích hợp |
| **Security Owner** | Đánh giá role, SoD, dữ liệu nhạy cảm và quyền đặc biệt |
| **Change Advisory Board (CAB)** | Duyệt thay đổi rủi ro cao hoặc liên nhóm theo cơ chế dự án |
| **Release/Cutover Manager** | Kiểm soát promotion và trạng thái release ở giai đoạn chuyển đổi |

Một người có thể kiêm vai trò trong dự án nhỏ, nhưng thay đổi rủi ro cao cần người phê duyệt độc lập và dấu vết đầy đủ.

## 10. Bộ kiểm thử và tiêu chí nghiệm thu

### 10.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **CFG-01** | Chốt baseline SIT | Có version, build, data set, owner và phê duyệt |
| **CFG-02** | Nhóm A yêu cầu đổi workflow PO | Có change ID và impact assessment |
| **CFG-03** | Nhóm B đang chạy test dùng cùng workflow | Thay đổi bị hoãn hoặc test run được dừng/đánh dấu ảnh hưởng |
| **CFG-04** | Hai người sửa cùng đối tượng cấu hình | Lock/version check ngăn ghi đè không kiểm soát |
| **CFG-05** | Change request thiếu owner hoặc giá trị trước/sau | Không được phê duyệt |
| **CFG-06** | Thay đổi mapping GL | Finance, AP, AR, kho và báo cáo được đánh giá ảnh hưởng |
| **CFG-07** | Thay đổi role | Test quyền cho phép/từ chối và SoD được chạy lại |
| **CFG-08** | Promotion gói cấu hình từ DEV sang SIT | Đúng version, dependency và môi trường |
| **CFG-09** | Gói phụ thuộc thất bại | Dừng gói phụ thuộc phía sau và ghi trạng thái |
| **CFG-10** | Cấu hình thay đổi sau UAT PASS | Kết quả cũ giữ baseline cũ; test bị ảnh hưởng được đánh giá lại |
| **CFG-11** | Chạy smoke sau triển khai | Luồng trọng yếu đạt trước khi mở test |
| **CFG-12** | Chạy targeted regression | Tất cả test trong impact list có kết quả |
| **CFG-13** | Rollback cấu hình | Khôi phục đúng version và chạy smoke/regression |
| **CFG-14** | Emergency change | Có phê duyệt theo chính sách và hậu kiểm |
| **CFG-15** | Thay đổi trong cửa sổ test | Nhóm liên quan nhận thông báo và lịch mới |
| **CFG-16** | So sánh baseline trước/sau | Diff giải thích được mọi thay đổi trong phạm vi |
| **CFG-17** | Dữ liệu test bị reset bởi nhóm khác | Test run bị đánh dấu ảnh hưởng và được khởi tạo lại |
| **CFG-18** | Thay đổi cấu hình ảnh hưởng báo cáo | KPI/lineage và đối soát được kiểm tra lại |
| **CFG-19** | Thay đổi endpoint môi trường | Không gửi dữ liệu test tới hệ thống thật |
| **CFG-20** | Đóng change request | Có version, test evidence, defect và sign-off |

### 10.2. Tiêu chí nghiệm thu

Quản lý thay đổi cấu hình trong giai đoạn kiểm thử đạt yêu cầu khi:

- Mỗi vòng kiểm thử có baseline nhận diện được.
- Mỗi thay đổi có change ID, owner, lý do, giá trị trước/sau và môi trường.
- Thay đổi dùng chung được đánh giá ảnh hưởng tới các nhóm và test case.
- Không có thay đổi ngoài lịch hoặc ngoài phê duyệt trong môi trường kiểm soát.
- Xung đột sửa đồng thời được ngăn hoặc phát hiện.
- Gói cấu hình được version hóa và promotion theo dependency.
- Mỗi thay đổi có smoke, retest/regression phù hợp và bằng chứng.
- Kết quả test cũ không bị gán nhầm sang baseline mới.
- Rollback có thể thực hiện theo kế hoạch và có hậu kiểm.
- Defect, change request và test run liên kết truy vết được.

### 10.3. Điều kiện cho phép nhóm tiếp tục test

Test Manager chỉ mở lại môi trường cho các nhóm khi:

1. Triển khai đã hoàn tất và version được xác minh.
2. Smoke test trọng yếu đạt.
3. Baseline mới đã được công bố.
4. Các test run bị gián đoạn đã được đánh dấu và phân công chạy lại.
5. Nhóm liên quan đã nhận thông báo về thay đổi và phạm vi ảnh hưởng.
6. Không còn blocker môi trường chưa có owner hoặc quyết định xử lý.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Sửa cấu hình trực tiếp khi nhóm khác đang test | Kết quả test không thể tái lập | Change request, lịch và thông báo |
| Không lưu baseline | Không biết test chạy trên cấu hình nào | Version/snapshot theo từng vòng |
| Chỉ thông báo sau khi thay đổi | Nhóm khác đã chạy test trên trạng thái không rõ | Duyệt và thông báo trước cửa sổ |
| Không phân tích phụ thuộc | Bỏ sót test liên phân hệ | Impact map và dependency graph |
| Chỉ chạy lại test bị lỗi | Regression khác có thể bị hỏng | Retest cộng targeted regression |
| Ghi đè cấu hình cũ | Mất khả năng rollback | Versioning và snapshot |
| Cùng người yêu cầu, sửa và duyệt | Thiếu kiểm soát thay đổi | Tách nhiệm vụ theo rủi ro |
| Dùng chung dữ liệu test không có owner | Nhóm khác làm thay đổi trạng thái dữ liệu | Test data owner, ID và reset plan |
| Coi rollback là hoàn tác mọi giao dịch | Chứng từ đã phát sinh vẫn còn | Xử lý riêng cấu hình và trạng thái nghiệp vụ |
| Đổi baseline nhưng giữ nguyên kết quả PASS | Bằng chứng không phản ánh điều kiện hiện tại | Liên kết test run với baseline |
| Cấu hình môi trường test trỏ sang dịch vụ thật | Gây tác động ngoài phạm vi test | Environment-specific parameters và kiểm thử endpoint |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Đánh giá thay đổi ngưỡng duyệt

Baseline SIT đang chuyển PO trên 100 triệu đồng lên Giám đốc mua hàng. Nhóm Procurement đề nghị CR-017 đổi ngưỡng lên 150 triệu đồng. Ba test case: PO-APR-01 = 80 triệu; PO-APR-02 = 120 triệu; PO-APR-03 = 160 triệu.

**Yêu cầu:** Xác định test bị ảnh hưởng, người cần tham gia duyệt và bằng chứng cần lưu.

**Tự đối chiếu:** PO-APR-02 đổi tuyến duyệt trực tiếp; PO-APR-01 và PO-APR-03 là test biên cần targeted regression. Procurement Owner xác nhận nghiệp vụ, Configuration Owner đánh giá kỹ thuật, Test Manager xác định test run, Finance/Budget Owner tham gia nếu hạn mức ngân sách liên quan. Lưu baseline cũ/mới, giá trị trước/sau, phê duyệt, log triển khai và kết quả test.

### Bài 2 — Xung đột môi trường dùng chung

Nhóm Warehouse đang chạy test nhận hàng end-to-end trên SIT. Nhóm Finance muốn đổi mapping tài khoản GR/IR ngay trong cùng cửa sổ để kiểm tra một defect.

**Yêu cầu:** Điều phối thế nào để tránh làm mất tính hợp lệ của test run?

**Tự đối chiếu:** Tạo change request và impact assessment; xác định receipt, AP, GL và báo cáo bị ảnh hưởng. Nếu có thể, hoãn tới cửa sổ đã thống nhất hoặc dùng môi trường riêng. Nếu bắt buộc triển khai, dừng/đánh dấu test run liên quan, thông báo Warehouse, backup/version cấu hình, triển khai, smoke và regression, công bố baseline mới rồi mới mở lại.

### Bài 3 — Thay đổi quyền trong khi UAT

Security thay role của AP Clerk trong khi nhóm AP đang kiểm thử tạo và duyệt lô thanh toán.

**Yêu cầu:** Những test nào phải đánh giá lại?

**Tự đối chiếu:** Kiểm tra quyền xem hóa đơn, tạo lô, sửa người thụ hưởng, phê duyệt, export, SoD và phạm vi pháp nhân. Test các đường được phép và bị từ chối; kiểm tra workflow và session hiện hành. UAT run trước thay đổi vẫn gắn baseline cũ; các test liên quan phải chạy lại trên role baseline mới.

### Bài 4 — Quyết định rollback

Một thay đổi workflow đã triển khai làm PO vượt hạn mức được duyệt mà không qua cấp kiểm soát. Smoke test phát hiện lỗi và cửa sổ kiểm thử còn 30 phút.

**Yêu cầu:** Đề xuất quyết định và các bước sau đó.

**Tự đối chiếu:** Đánh giá mức rủi ro cao; dừng các test liên quan, báo Process Owner/Test Manager/Environment Owner, kích hoạt rollback theo phê duyệt, khôi phục version trước, kiểm tra các PO đã phát sinh trong thời gian cấu hình mới và xử lý riêng trạng thái nghiệp vụ. Chạy smoke/regression sau rollback, ghi defect/change record và chỉ mở lại môi trường khi có xác nhận.

### Bài 5 — Xác định kết quả test có còn hiệu lực

Một test case đã PASS trên baseline CFG-SIT-04. Sau đó cấu hình thuế được thay đổi trong CFG-SIT-05; test case dùng chính quy tắc thuế này nhưng chưa được chạy lại.

**Yêu cầu:** Trạng thái bằng chứng nên được xử lý thế nào?

**Tự đối chiếu:** Giữ kết quả PASS lịch sử gắn CFG-SIT-04. Đánh dấu cần đánh giá lại/invalidated cho mục đích kết luận trên CFG-SIT-05; chạy retest hoặc regression phù hợp với dữ liệu và cấu hình mới. Không đổi kết quả cũ thành PASS trên baseline mới.

## Ghi nhớ

Khi nhiều nhóm cùng kiểm thử ERP, cấu hình là một phần của điều kiện test và phải được quản lý như một phiên bản có thể truy vết. Mỗi thay đổi cần change request, owner, giá trị trước/sau, đánh giá ảnh hưởng, phê duyệt, cửa sổ triển khai và kế hoạch rollback. Môi trường dùng chung cần lịch, lock hoặc version check, thông báo và baseline mới sau thay đổi. Test run cũ luôn gắn với baseline lúc chạy; thay đổi cấu hình có thể yêu cầu smoke, retest hoặc regression và không được sửa lại bằng chứng lịch sử. **Chỉ mở lại kiểm thử khi cấu hình đã xác minh, baseline mới được công bố và các nhóm biết rõ test nào cần chạy lại.**
