# Theo dõi trạng thái triển khai cấu hình và phân loại lỗi do phạm vi, tổ chức hoặc dữ liệu thiếu

Một hoạt động cấu hình được đánh dấu hoàn thành chưa chứng minh rằng quy trình đã chạy được tại hệ thống cần sử dụng. Người triển khai SAP Functional phải nối được ba loại bằng chứng: thay đổi nào đã được thực hiện, thay đổi ấy đã có hiệu lực ở đâu, và chứng từ nghiệp vụ đã tạo ra kết quả gì.

Bài học này hướng dẫn cách theo dõi cấu hình SAP S/4HANA Cloud Public Edition từ SAP Central Business Configuration (CBC) đến hệ thống đích, sau đó phân loại lỗi theo phạm vi nghiệp vụ, cơ cấu tổ chức, cấu hình chi tiết và dữ liệu. Mục tiêu là tìm đúng đối tượng cần sửa, giao đúng người xử lý và kiểm thử lại bằng chứng từ cùng bút toán liên quan.

Sau khi học, bạn có thể:

- Phân biệt tiến độ hoạt động, triển khai, kích hoạt, nhập chuyển đổi và mức sẵn sàng nghiệp vụ.
- Xác định hệ thống, tenant, phiên bản và lần triển khai liên quan đến một lỗi.
- Tách lỗi phạm vi, tổ chức và thiếu dữ liệu chủ khỏi lỗi phân quyền hoặc trạng thái giao dịch.
- Lập hồ sơ lỗi có bằng chứng và điều kiện kiểm thử lại rõ ràng.
- Đối chiếu một luồng mua hàng, nhập kho và hóa đơn để biết phần nào đã thành công.

## 1. Theo dõi một chuỗi điều kiện, không chỉ một biểu tượng trạng thái

Hãy xem quy trình nghiệp vụ như một chuỗi điều kiện cần được kiểm chứng. Mỗi điều kiện trả lời một câu hỏi riêng.

| Lớp kiểm chứng | Câu hỏi cần trả lời | Bằng chứng nên có |
|---|---|---|
| Phạm vi | Quy trình có thuộc phạm vi được hỗ trợ và được chọn cho trường hợp này không? | Phạm vi, quốc gia/khu vực, phiên bản, quyết định thiết kế |
| Tổ chức | Các đơn vị và quan hệ cần thiết có đúng không? | Mã đơn vị, quan hệ gán, kết quả kiểm tra tại hệ thống cần dùng |
| Cấu hình | Giá trị nghiệp vụ cần dùng đã được lưu đúng chưa? | ID hoạt động, khóa cấu hình, giá trị trước/sau, thay đổi liên quan |
| Triển khai và chuyển đổi | Đúng phiên bản thay đổi đã đến đúng nơi và xử lý xong chưa? | Deployment ID, staging, transport/collection, log theo hệ thống |
| Điều kiện vận hành | Dữ liệu, quyền và thiết lập riêng tại đích đã đủ chưa? | Dữ liệu chủ theo tổ chức, người dùng kiểm thử, thiết lập tại đích |
| Nghiệp vụ | Giao dịch có tạo đúng chứng từ và tác động tài chính không? | Số chứng từ, trạng thái, lượng, giá trị, bút toán và đối chiếu |

Bảng này là khung làm việc để điều tra. Không phải mọi lỗi đều bắt đầu ở lớp đầu tiên. Khi thông báo chỉ rõ một business partner thiếu dữ liệu tại một company code, hãy kiểm tra cặp khóa đó trước; đồng thời giữ lại thông tin triển khai để biết dữ liệu được kiểm tra ở đúng hệ thống hay chưa.

Trạng thái hoạt động cấu hình trong CBC có các giá trị như Open, Reopened, In Progress và Completed. Các trạng thái hoạt động cấu hình nghiệp vụ có thể được quản lý thủ công. Vì vậy, Completed thể hiện tiến độ công việc của nhóm, không thay cho kết quả kiểm thử giao dịch. [Tài liệu SAP Central Business Configuration](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf).

Ví dụ, chuyên gia đã nhập một tham số tại môi trường nguồn và đánh dấu hoạt động Completed. Người kiểm thử tại hệ thống test vẫn dùng phiên bản cũ vì thay đổi chưa được nhập vào test. Hai quan sát này có thể cùng đúng. Cần ghi rõ đối tượng và hệ thống đi kèm mỗi trạng thái trước khi kết luận có mâu thuẫn.

## 2. Xác định bối cảnh trước khi đọc trạng thái

### 2.1. Ghi đủ nơi phát sinh và nơi cần sử dụng thay đổi

Trước khi mở log, hãy hoàn thành một dòng nhận diện:

```text
Workspace/line → hệ thống và tenant nguồn → hệ thống và tenant đích
→ release → loại nội dung → ID thay đổi → thời điểm quan sát
```

Trong một dự án có nhiều hệ thống, chữ “DEV” hoặc “TEST” trên bảng theo dõi nội bộ chưa đủ. Cần biết tenant nào được dùng để cấu hình, nơi nào chạy giao dịch kiểm thử và người báo lỗi đang đăng nhập vào đâu. Trường hợp cùng mã plant có dữ liệu ở một hệ thống nhưng chưa có ở hệ thống khác không được xử lý bằng cách so sánh hai ảnh chụp thiếu thông tin môi trường.

Đối với landscape ba hệ thống, phải theo dõi riêng chặng CBC đến deployment target và chặng chuyển nội dung đến test/production. Để chọn đúng công cụ cho từng loại nội dung, đối chiếu tài liệu landscape đang sử dụng; không suy rằng một lần triển khai CBC đồng thời hoàn tất mọi chặng vận chuyển. [Tools and Apps for Transports](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/2cda8c9948ed4908a36fd24cbc69b87e.html?latest=&locale=en-US).

Không áp nguyên trình tự ba hệ thống vào landscape hai hệ thống. Chẳng hạn, tài liệu Manual Rework của CBC nêu rõ cơ chế này dành cho landscape hai hệ thống. Khi gặp yêu cầu làm lại thủ công, xác nhận nó thuộc đúng landscape và đúng hoạt động thay vì gọi mọi thiết lập tại đích là “manual rework”. [Performing Manual Rework](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/ad908f2c3ded419c99fa9cd68ae4a79a.html).

### 2.2. Kiểm tra phạm vi và thiết lập riêng tại đích

Danh sách hoạt động cấu hình phụ thuộc phạm vi nghiệp vụ và quốc gia/khu vực đã chọn. Một số current settings được duy trì riêng trong từng hệ thống test/production qua ứng dụng thích hợp; không nên giả định toàn bộ giá trị đều được vận chuyển từ nguồn. Trong ứng dụng Implementation Activities của mô hình được SAP mô tả, chỉ current settings cho phép sửa, còn các giá trị đã vận chuyển có thể chỉ đọc. [SAP Learning: Product-Specific Configuration and Current Settings](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/defining-product-specific-configuration-values-and-transporting-business-configuration_f21ef934-33bb-4639-870b-85ef77baddf8).

Với một giá trị thiếu ở test, cần phân biệt ít nhất ba khả năng:

1. Giá trị phải được vận chuyển nhưng chưa đến test.
2. Giá trị thuộc thiết lập riêng tại test và chưa được duy trì tại đó.
3. Giá trị được kỳ vọng sai vì đối tượng hoặc tổ hợp khóa đang kiểm tra khác thiết kế.

Cách sửa phụ thuộc khả năng được chứng minh. Tạo giá trị trực tiếp tại test khi đối tượng phải đi qua quy trình vận chuyển có thể khiến kết quả kiểm thử không phản ánh phiên bản nguồn.

## 3. Đọc triển khai và staging tại đúng cấp

### 3.1. Từ tổng quan đến hoạt động gây lỗi

Trong landscape ba hệ thống, từ Deployment Target, mở Deployment History rồi dùng Go to Deployment Target để xem Display Business Configuration Stagings. Kiểm tra điều kiện truy cập trước khi kết luận màn hình thiếu chức năng. Staging loại CBC được hoàn thành tự động; staging loại Customer có phần hoàn tất thủ công theo quy trình tương ứng. [Checking the Deployment Details](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/b46fe517414f47299c3ff0b8921dc2d0.html).

Khi mở một lần triển khai, hãy ghi:

- ID bên ngoài và ID staging liên quan, nếu màn hình cung cấp.
- Loại triển khai, loại staging, hệ thống đích và thời điểm.
- Trạng thái tổng thể cùng hoạt động lỗi cụ thể.
- Thông báo đầy đủ, đối tượng được nhắc đến và các bước phụ thuộc.
- Sự kiện cuối cùng trong log và bằng chứng có hoặc chưa có tiến triển.

Không chọn một dòng chỉ vì nó nằm trên cùng danh sách. Phải chứng minh dòng đó chứa thay đổi đang điều tra. Một lần triển khai mới hơn có thể không liên quan đến cấu hình bị thiếu; một lần cũ hơn có thể là nơi bắt đầu lỗi chưa được khắc phục.

### 3.2. Những trạng thái dễ bị đọc quá mức

Các diễn giải ngắn sau cần được đặt trong đúng màn hình staging:

| Trạng thái | Ý nghĩa cần giữ |
|---|---|
| Transfer Completed | Nội dung đã chuyển thành hoạt động staging; chưa chứng minh kích hoạt xong. |
| Activation in Progress | Kích hoạt đang trong tiến trình. |
| Activation Failed | Có hoạt động kích hoạt thất bại. |
| Activation Stopped | Kích hoạt dừng do điều kiện nghiêm trọng. |
| Activation Completed | Các hoạt động kích hoạt đã xử lý đúng. |

Staging Cancelled không phải thao tác rollback; việc hủy có thể khiến thay đổi/lỗi bị bỏ qua trong báo cáo. Release Failed cũng cần xem lỗi và phụ thuộc cụ thể. Đối chiếu chi tiết theo [Stagings States](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b249d650b15e4b3d9fc2077ee921abd0/905281332fdc43339aebcbae644bde0c.html).

Sau khi thấy Activation Completed, câu hỏi tiếp theo của chuyên gia nghiệp vụ là: “Đây có phải đúng phiên bản, đúng nơi và đúng đối tượng của ca kiểm thử không?”. Một trạng thái thành công ở lần triển khai khác không loại trừ lỗi của ca hiện tại.

Nếu log chỉ ra hoạt động A thiếu đối tượng do hoạt động B cung cấp, hãy giữ cả hai trong hồ sơ. Sửa A bằng một giá trị tạm không có trong thiết kế có thể che lỗi ở B. Cần kiểm tra thứ tự phụ thuộc và phương án xử lý được hỗ trợ cho tình trạng đang gặp.

### 3.3. Thời gian dài chưa đủ chứng minh bị treo

“Đã chạy 30 phút” là một quan sát thời gian, chưa phải nguyên nhân. Bổ sung trạng thái hoạt động, sự kiện cuối, tiến triển giữa hai lần đọc, loại nội dung và tình trạng hệ thống. Không tự đặt một thời hạn chung cho mọi triển khai.

Ví dụ, lúc 09:00 và 09:10 cùng hiển thị In Progress nhưng log có thêm hoạt động hoàn thành thì tiến trình vẫn có bằng chứng tiến triển. Nếu không có sự kiện mới, cần điều tra tiếp bằng log và thông tin vận hành; điều đó cũng chưa tự cho phép khởi động lại hoặc tạo một lần triển khai trùng. SAP có tài liệu riêng về các trường hợp nhập kéo dài, cần đối chiếu bối cảnh xử lý cụ thể. [KBA 3216638](https://userapps.support.sap.com/sap/support/knowledge/en/3216638).

## 4. Theo dõi chặng nhập chuyển đổi tách khỏi CBC

Nếu thay đổi được đưa đến hệ thống khác bằng transport hoặc software collection, ghi riêng ID, loại nội dung, hệ thống nhận, trạng thái nhập và phần xử lý sau nhập. Không dùng trạng thái ở hệ thống nguồn thay cho bằng chứng tại hệ thống nhận.

Một số trạng thái collection cần phân biệt:

| Trạng thái | Cách hiểu ngắn |
|---|---|
| Ready for Import | Sẵn sàng nhập; chưa chứng minh đã nhập. |
| Importing | Đang nhập. |
| Partially Imported | Chỉ nhập một phần. |
| Imported with Errors | Có lỗi khi nhập. |
| Imported Successfully, Postprocessing Pending/Failed | Nhập thành công nhưng hậu xử lý còn chờ hoặc thất bại. |

Forwarded không xác nhận đã nhập ở hệ thống kế tiếp. Set as Imported là thao tác quản lý trạng thái trong điều kiện được hỗ trợ, không tự sửa nội dung lỗi. Các hành động khả dụng phụ thuộc loại, trạng thái và landscape. [Possible Actions and Status Values of Software Collections](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/bf9445c382064d6da7062a1055e94568.html).

Về cách điều tra, hãy theo một đối tượng cụ thể:

```text
Khóa cấu hình cần dùng
→ thay đổi chứa khóa đó
→ lần xuất/phát hành liên quan
→ lần nhập tại hệ thống nhận
→ kết quả hậu xử lý
→ giá trị đọc được và ca kiểm thử tại hệ thống nhận
```

Nếu một collection chỉ nhập được một phần, cần biết phần thất bại có chứa đối tượng của lỗi hiện tại hay không. Không thể kết luận mọi quy trình đều hỏng, cũng không thể kết luận phần quan trọng đã thành công chỉ vì tỷ lệ nhập cao.

Việc nhập lại phải dựa trên loại nội dung, nguyên nhân và hướng dẫn phù hợp. Có những trường hợp developer transport ở trạng thái Imported with Errors không thể đơn giản dùng lại thao tác nhập. Vì vậy, “bấm nhập lại đến khi xanh” không phải một quy trình điều tra. [KBA 3715508](https://userapps.support.sap.com/sap/support/knowledge/en/3715508).

## 5. Phân loại lỗi theo đối tượng thiếu hoặc sai

### 5.1. Ma trận phân loại ban đầu

Đây là ma trận làm việc của nhóm triển khai. Tên nhóm lỗi không thay cho thông báo thật từ hệ thống.

| Nhóm | Dấu hiệu gợi ý | Bằng chứng cần lấy | Hướng xử lý sau khi xác nhận |
|---|---|---|---|
| Phạm vi chưa phù hợp | Không tìm thấy quy trình/hoạt động kỳ vọng | Release, quốc gia/khu vực, phạm vi được hỗ trợ và phạm vi đã chọn | Làm rõ thiết kế hoặc thay đổi phạm vi qua quy trình dự án |
| Chưa có hiệu lực tại đích | Có ở nguồn nhưng không có ở nơi kiểm thử | Cùng khóa ở hai nơi; ID và log chặng chuyển đổi | Hoàn tất chặng còn thiếu hoặc xử lý lỗi triển khai liên quan |
| Tổ chức hoặc quan hệ gán | Đơn vị không tồn tại hoặc tổ hợp không hợp lệ | Mã đơn vị và quan hệ đúng theo thiết kế ở đích | Bổ sung/sửa tổ chức tại nơi quản lý phù hợp |
| Cấu hình chi tiết/current settings | Đơn vị đúng nhưng thiếu quy tắc cần dùng | Khóa quy tắc, giá trị, vị trí quản lý và phạm vi áp dụng | Sửa đúng hoạt động hoặc thiết lập riêng tại đích |
| Dữ liệu chủ thiếu phân đoạn | Mã đối tượng có nhưng không dùng được trong đơn vị cụ thể | Business partner/material và phân đoạn theo tổ chức | Mở rộng hoặc sửa dữ liệu chủ được phê duyệt |
| Quyền hoặc bộ lọc | Người này thấy được, người khác không thấy cùng đối tượng | Người dùng, vai trò, giới hạn dữ liệu, bộ lọc đang áp dụng | Điều chỉnh quyền theo nhu cầu hoặc sửa bộ lọc |
| Trạng thái chứng từ/kỳ | Dữ liệu có nhưng bước tiếp theo bị chặn | Trạng thái, ngày, kỳ, bước trước, block và lịch sử | Xử lý điều kiện giao dịch hoặc phê duyệt tương ứng |
| Tích hợp/mở rộng | Giao dịch nội bộ được nhưng luồng ngoài hoặc phần mở rộng lỗi | Message/correlation ID, mapping, giao tiếp, log phần mở rộng | Giao nhóm tích hợp/mở rộng với dữ kiện nghiệp vụ liên quan |

Một lỗi có thể có nguyên nhân chính và điều kiện phụ. Chẳng hạn, giao dịch báo thiếu tài khoản vì quy tắc xác định tài khoản chưa có; người điều tra đồng thời thiếu quyền mở ứng dụng cấu hình. Quyền của người điều tra cần được xử lý để lấy bằng chứng, nhưng không vì vậy đổi nguyên nhân nghiệp vụ thành lỗi phân quyền.

### 5.2. Phân biệt thiếu tổ chức với thiếu dữ liệu trong tổ chức

Ba câu sau nói về ba đối tượng khác nhau:

- “Plant P200 chưa tồn tại tại hệ thống test.”
- “Plant P200 tồn tại nhưng quan hệ gán cần dùng chưa đúng.”
- “Material M100 tồn tại nhưng chưa được chuẩn bị cho plant P200.”

Với câu đầu, phải kiểm tra đơn vị và quá trình đưa tổ chức đến test. Với câu thứ hai, phải kiểm tra quan hệ theo thiết kế. Với câu thứ ba, tạo plant mới không giải quyết thiếu dữ liệu material ở plant đã tồn tại.

Tương tự, business partner đã có tên, địa chỉ và mã không chứng minh phần dữ liệu kế toán đã có cho mọi company code. SAP phân tách dữ liệu chung, dữ liệu company code và dữ liệu purchasing organization của supplier; các phân đoạn này có phạm vi tổ chức khác nhau. [Required Organizational Units for Supplier Master](https://help.sap.com/docs/s4hana-best-practices/create-supplier-master-bne-56ccaf9fbaf5bc19a4cd462421191488/required-organizational-units).

Hãy phát biểu lỗi bằng cặp hoặc bộ khóa đầy đủ. “Supplier S002 thiếu dữ liệu kế toán tại C200” có khả năng hành động cao hơn “supplier bị lỗi”. Nếu S002 đã hoạt động tại C100, thông tin này giúp khoanh vùng phân đoạn; nó không chứng minh dữ liệu C200 đã đầy đủ.

Trong evaluation workspace, việc thêm đơn vị tổ chức không đồng nghĩa tự có sẵn toàn bộ cấu hình và dữ liệu mẫu cho đơn vị mới. Vì vậy, một plant mới xuất hiện trong màn hình lựa chọn vẫn cần được chuẩn bị và kiểm thử riêng. [Phases and Activities in an Evaluation Workspace](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/7563ef19b20e4dee98e97324c7a7f809.html).

### 5.3. Không tìm thấy trên màn hình chưa chứng minh đối tượng không tồn tại

Trước khi đề nghị tạo mới một đối tượng, loại trừ việc đang dùng sai mã, sai hệ thống, sai ngày hiệu lực, bộ lọc hoặc phạm vi quyền. Khi cần đối chứng bằng người dùng khác, phải giữ nguyên hệ thống, ứng dụng và khóa tìm kiếm. Hai kết quả từ hai hệ thống khác nhau không phải phép kiểm tra phân quyền.

Ví dụ, người dùng U1 chỉ được xem C100 nên không tìm thấy dữ liệu C200. Người dùng U2 có quyền phù hợp thấy dữ liệu C200 trong cùng hệ thống. Bằng chứng hiện có hướng đến quyền hoặc giới hạn dữ liệu của U1; chưa có căn cứ tạo lại C200. Nếu cả U1 và U2 đều không thấy, tiếp tục kiểm tra đối tượng ở nguồn quản lý thay vì mặc định kết luận thiếu phạm vi.

## 6. Quy trình điều tra có thể lặp lại

### Bước 1: Cố định ca lỗi

Ghi hành động cụ thể: mở app nào, chọn đối tượng gì, nhập dữ liệu nào, tại thời điểm nào, kết quả mong đợi và kết quả thực tế. Lưu số chứng từ nháp hoặc chứng từ đã tạo nếu có. Sao chép mã thông báo và nội dung chi tiết khi hệ thống cung cấp; không thay bằng diễn giải “không chạy”.

Xác định bước đầu tiên thất bại trong luồng. Nếu nhập kho đã có chứng từ hợp lệ nhưng hóa đơn chưa ghi được, luồng chưa thất bại toàn bộ. Phần thành công là đầu mối để thu hẹp điều tra và là cơ sở kiểm soát tác động khi kiểm thử lại.

### Bước 2: Xác nhận nơi và phiên bản đang quan sát

Đối chiếu hệ thống, tenant, release và ID thay đổi với hồ sơ kiểm thử. Ghi cả thời điểm lỗi lẫn thời điểm lấy log. Nếu vừa có một lần triển khai sau thời điểm lỗi, phải phân biệt bằng chứng trước và sau thay đổi đó.

### Bước 3: Kiểm tra chuỗi triển khai liên quan

Từ khóa cấu hình hoặc đơn vị đang thiếu, tìm thay đổi chứa nó rồi kiểm tra trạng thái từng chặng. Nếu phần kích hoạt còn lỗi, ưu tiên lấy log hoạt động lỗi. Nếu chặng chuyển đến test chưa hoàn thành, chưa thể dùng test để kết luận giá trị đã lưu ở nguồn là sai.

### Bước 4: Kiểm tra phạm vi và tổ chức theo thiết kế

Đối chiếu quy trình, quốc gia/khu vực và đơn vị cần dùng. Giữ nguyên mã và quan hệ; tên hiển thị giống nhau không đảm bảo cùng một đối tượng. Nếu phạm vi chưa phù hợp, cần làm rõ quyết định thiết kế trước khi tạo các dữ liệu phụ để “thử cho chạy”.

### Bước 5: Kiểm tra dữ liệu và điều kiện vận hành

Kiểm tra đúng phân đoạn dữ liệu chủ, hiệu lực, trạng thái/block, các trường bắt buộc và thiết lập riêng tại đích có liên quan. Sau đó xem quyền, kỳ/ngày, trạng thái chứng từ và điều kiện tích hợp theo thông báo thực tế. Không cần kiểm tra mọi bảng cấu hình nếu thông báo đã chỉ rõ một đối tượng thiếu.

### Bước 6: Đưa ra giả thuyết có thể bác bỏ

Một giả thuyết tốt gồm đối tượng, điều kiện và cách kiểm chứng:

> Hóa đơn bị chặn vì bên xuất hóa đơn S002 chưa có dữ liệu kế toán tại C200 trong test. Kiểm tra S002/C200 bằng quyền phù hợp; nếu phân đoạn đã đầy đủ và hợp lệ, giả thuyết này không còn đủ để giải thích lỗi.

Tránh diễn đạt không kiểm chứng được như “hệ thống chưa đồng bộ”. Phải chỉ ra đồng bộ nội dung nào, từ đâu, đến đâu và bằng chứng nào đang thiếu.

### Bước 7: Sửa một nguyên nhân đã xác nhận và kiểm thử lại

Ghi thay đổi được thực hiện, người chịu trách nhiệm và nơi thực hiện. Dùng dữ liệu kiểm thử có kiểm soát để không vô tình tạo lại nhập kho hay hóa đơn đã ghi thành công. Nếu đổi dữ liệu khác ngoài nguyên nhân chính, ghi lại để người đọc biết phép kiểm thử đã thay những gì.

Kết quả kiểm thử lại cần bao gồm chứng từ và tác động nghiệp vụ, không chỉ thông báo lưu thành công. Với mua hàng, đó có thể là lịch sử PO, chứng từ vật tư, hóa đơn, chứng từ kế toán và phần còn mở. Với bán hàng, xem chuỗi giao hàng, xuất kho, billing và công nợ tương ứng; với sản xuất, xem kết quả tiêu hao, nhập thành phẩm và tập hợp chi phí theo ca đã thiết kế.

## 7. Mẫu hồ sơ lỗi đủ để bàn giao

Một hồ sơ tốt cho phép người nhận tái hiện lỗi hoặc kiểm tra trực tiếp đối tượng bị nghi ngờ mà không phải hỏi lại các dữ kiện căn bản.

```text
Mã lỗi nội bộ: CFG-008-01
Quy trình/bước: Mua hàng → Ghi hóa đơn tham chiếu PO
Môi trường/tenant/release: [ghi đúng môi trường đang lỗi]
Thời điểm và múi giờ: [thời điểm tái hiện]
Người dùng/ứng dụng: [user kiểm thử, app thực tế]
Khóa: company code, plant, PO/item, supplier, invoicing party
Kỳ vọng: ghi được hóa đơn theo dữ liệu kiểm thử đã duyệt
Thực tế: không tạo được chứng từ ghi sổ; thông báo chi tiết đính kèm
Bước đã thành công: số chứng từ nhập kho và chứng từ kế toán liên quan
Thay đổi liên quan: deployment/staging/transport/collection và hệ thống nhận
Bằng chứng: log, giá trị tại đích, phân đoạn dữ liệu chủ, ảnh có ngữ cảnh
Giả thuyết/nhóm lỗi: nêu rõ đối tượng và bằng chứng ủng hộ
Phép kiểm tra tiếp theo: kiểm tra nào sẽ xác nhận hoặc bác bỏ giả thuyết
Người xử lý: nhóm và người chịu trách nhiệm cụ thể
Điều kiện đóng: ca chạy lại, số chứng từ, lượng/giá trị, đối chiếu đạt
```

Trong báo cáo, tách “đã quan sát” khỏi “đang suy đoán”. Ví dụ: “Không tìm thấy S002/C200 khi kiểm tra bằng quyền phù hợp” là quan sát; “migration bỏ sót phân đoạn” là giả thuyết về nguồn gốc. Muốn kết luận migration bỏ sót, cần thêm kết quả tải hoặc phạm vi dữ liệu được giao.

Giao lỗi theo đối tượng đã xác nhận:

| Đối tượng chính | Nhóm thường cần phối hợp | Nội dung bàn giao |
|---|---|---|
| Phạm vi/quyết định quy trình | Chủ quy trình, chuyên gia giải pháp | Kỳ vọng, phạm vi hiện tại, khoảng thiếu cần quyết định |
| Tổ chức và quan hệ | Nhóm CBC/tổ chức cùng chuyên gia nghiệp vụ | Mã đơn vị, quan hệ mong đợi, trạng thái tại nguồn và đích |
| Cấu hình/transport | Chuyên gia cấu hình và quản lý chuyển đổi | Khóa, giá trị, ID thay đổi, log lỗi/phụ thuộc |
| Dữ liệu chủ | Chủ dữ liệu và nhóm FI/MM/SD tương ứng | Mã đối tượng, phân đoạn, trường thiếu, hệ thống cần sửa |
| Quyền | Nhóm phân quyền cùng chủ quy trình | Thao tác được phép, đơn vị cần truy cập, ca đối chứng |
| Tích hợp | Nhóm tích hợp cùng chuyên gia nghiệp vụ | ID thông điệp, chiều gửi/nhận, mapping và đối tượng nghiệp vụ |

Không chuyển trách nhiệm chỉ dựa trên ứng dụng đang hiện lỗi. Hóa đơn xuất hiện trong app kế toán nhưng nguyên nhân có thể là dữ liệu creditor, cấu hình xác định tài khoản hoặc điều kiện của chứng từ tham chiếu. Người nhận cần biết đối tượng lỗi, không chỉ tên app.

## 8. Ca thực hành: plant mới nhận hàng được nhưng hóa đơn chưa ghi được

### 8.1. Dữ kiện và giới hạn của mô hình

Toàn bộ mã, thời điểm và số tiền trong ca này là giả định phục vụ học tập. Không dùng chúng làm mã cấu hình hoặc tài khoản mặc định của SAP.

Dự án dùng landscape ba hệ thống. Ca kiểm thử thực hiện trong hệ thống test sau khi bổ sung plant P200 cho company code C200. Purchasing organization O200 đã được chuẩn bị theo thiết kế của ca.

| Thành phần | Dữ kiện của ca |
|---|---|
| Vật tư | M100, hàng tồn kho được định giá |
| Đơn vị | Chiếc |
| PO | PO-TEST-008, dòng 10, số lượng 100 |
| Đơn giá dùng cho mọi bước | 100.000 VND/chiếc |
| Supplier của PO | S001, dữ liệu cần dùng cho PO đã hợp lệ |
| Bên xuất hóa đơn được chọn tại bước hóa đơn | S002; về nghiệp vụ được phép xuất hóa đơn cho giao dịch này |
| Nhập kho đã ghi | 60 chiếc tại P200 |
| Hóa đơn đang kiểm thử | 40 chiếc, cùng đơn giá, tham chiếu PO |
| Giả định kế toán | Bỏ qua thuế, chi phí bổ sung, chênh lệch giá/tỷ giá; không có xuất kho, trả hàng hay chứng từ khác |
| Điều kiện còn lại | Kỳ mở, quyền phù hợp và các cấu hình cần thiết khác đã được xác nhận cho ca |

Bên xuất hóa đơn là đối tượng công nợ của hóa đơn và có thể khác supplier của PO theo trường hợp nghiệp vụ. Khi điều tra phải kiểm tra đúng đối tượng được dùng trên hóa đơn. [Entering a Supplier Invoice](https://help.sap.com/docs/sap_s4hana_cloud/0e602d466b99490187fcbb30d1dc897c/83d119f21d55487aa237972f22643d02.html?q=text+adopted+in+the+target+document).

Đề bài bắt đầu từ một PO và một lần nhập kho hợp lệ đã có. Không suy từ dữ kiện này rằng mọi hệ thống đều cho phép các bước trước chạy khi dữ liệu kế toán của supplier còn thiếu. Ở đây, supplier S001 và bên xuất hóa đơn S002 là hai đối tượng khác nhau.

### 8.2. Các bằng chứng được cung cấp

1. Lần triển khai DEP-TEST-008 chứa phần tổ chức liên quan đã hoàn tất triển khai và kích hoạt tại deployment target.
2. Transport TR-TEST-008 chứa thay đổi cần dùng đã được nhập thành công tại test, phần hậu xử lý liên quan đã hoàn tất.
3. Tại test, P200 tồn tại và các quan hệ của C200/P200/O200 dùng trong ca khớp thiết kế.
4. Material M100 đã có dữ liệu cần thiết tại P200; nhập kho tạo chứng từ vật tư GR-008 và chứng từ kế toán FI-GR-008.
5. Khi ghi hóa đơn cho 40 chiếc với bên xuất hóa đơn S002, hệ thống trả thông báo chi tiết chỉ ra dữ liệu kế toán của S002 tại C200 chưa được duy trì. Đây là mô tả bằng chứng của ca, không phải trích nguyên văn một mã lỗi chuẩn.
6. Kiểm tra bằng quyền phù hợp xác nhận S002 có dữ liệu chung, có dữ liệu kế toán ở C100 nhưng chưa có phân đoạn tại C200.
7. Lần thử hóa đơn chưa tạo chứng từ ghi sổ. Không có hóa đơn khác cho số lượng 40 chiếc này.

Chỉ dựa vào mục 1 và 2 chưa đủ kết luận nghiệp vụ sẵn sàng. Ngược lại, mục 5 và 6 cung cấp đối tượng thiếu rõ ràng: dữ liệu chủ của S002 tại C200. P200 đã tồn tại; tạo thêm plant hoặc triển khai lại tổ chức không giải quyết đúng đối tượng đang thiếu.

### 8.3. Phân loại và xử lý nguyên nhân

Phân loại ban đầu là **thiếu phân đoạn dữ liệu chủ theo company code**, với chủ dữ liệu supplier và chuyên gia FI chịu trách nhiệm xác nhận nội dung. Chưa có bằng chứng để gọi đây là lỗi phạm vi hoặc lỗi kích hoạt.

Nhóm dữ liệu cần xác nhận S002 đúng là bên xuất hóa đơn của ca, sau đó bổ sung dữ liệu kế toán tại C200 theo thiết kế đã duyệt. Không sao chép máy móc từ C100: company code đích có thể dùng quy tắc và giá trị khác. Dữ liệu reconciliation account là một trường bắt buộc khi duy trì phần company code của supplier theo tài liệu SAP; phải dùng tài khoản hợp lệ của thiết kế C200. [Maintaining Supplier Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/d8f46a7bd01140868d66999973f509a4.html).

Sau khi lưu và xác nhận phân đoạn đã có hiệu lực tại test, chạy lại đúng bước hóa đơn. Trước khi ghi, kiểm tra lại lịch sử để bảo đảm lần thử trước chưa tạo chứng từ. Không nhập kho thêm 60 chiếc chỉ để chạy lại toàn bộ luồng.

### 8.4. Dự kiến số lượng và bút toán

Giá trị PO theo dữ kiện: `100 × 100.000 = 10.000.000 VND`.

Giá trị nhập kho đã ghi: `60 × 100.000 = 6.000.000 VND`.

Trong mô hình hàng tồn kho được định giá đang dùng, nhập kho ghi Nợ tồn kho và Có GR/IR; hóa đơn tương ứng ghi Nợ GR/IR và Có công nợ bên xuất hóa đơn. Đây là cơ sở đối chiếu của ca; các tình huống định giá hoặc loại mua khác cần kỳ vọng riêng. [SAP Learning: Procure-to-Pay Process](https://learning.sap.com/courses/explaining-payables-invoice-processing/exploring-the-procure-to-pay-process_d7a4061e-3d6a-44ff-bab5-e548bc258dfc).

| Sự kiện | Nợ | Có | Giá trị |
|---|---|---|---:|
| Nhập kho 60 chiếc đã thành công | Tồn kho | GR/IR | 6.000.000 VND |
| Lần thử hóa đơn bị chặn, chưa ghi sổ | Không có bút toán từ lần thử này | Không có bút toán từ lần thử này | 0 VND |
| Hóa đơn 40 chiếc sau khi sửa dữ liệu | GR/IR | Công nợ phải trả S002 | 4.000.000 VND |

Ngay trước khi sửa dữ liệu, theo giả định không có giao dịch khác, tác động của ca gồm tồn kho Nợ 6.000.000 VND và GR/IR Có 6.000.000 VND. Không có khoản phải trả 4.000.000 VND từ hóa đơn đang bị chặn.

Sau khi hóa đơn 40 chiếc được ghi thành công:

- Tồn kho vẫn có tác động tăng 6.000.000 VND vì ca chưa có xuất kho.
- Công nợ phải trả phát sinh Có 4.000.000 VND cho S002 tại C200.
- GR/IR còn Có `6.000.000 − 4.000.000 = 2.000.000 VND`.
- Lượng đã nhận chưa có hóa đơn: `60 − 40 = 20 chiếc`.
- Lượng PO chưa nhận: `100 − 60 = 40 chiếc`.

Không cộng 20 chiếc và 40 chiếc thành “hàng đã nhận chưa có hóa đơn”. Hai đại lượng mô tả hai trạng thái khác nhau. Số dư GR/IR Có 2.000.000 VND phù hợp với 20 chiếc đã nhận chưa có hóa đơn trong giả định của ca; nó không tự chứng minh triển khai bị lỗi.

Bút toán công nợ ở sổ phụ supplier và tác động tài khoản đối ứng tổng hợp không phải hai khoản nợ độc lập để cộng gấp đôi. Khi đối chiếu, kiểm tra đúng chứng từ và cấp báo cáo thay vì cộng các góc nhìn của cùng một phát sinh.

### 8.5. Điều kiện chấp nhận kết quả

Ca đạt khi có đủ bằng chứng sau:

1. S002 có dữ liệu kế toán hợp lệ tại C200 trong test.
2. Hóa đơn 40 chiếc ghi thành công, tham chiếu đúng PO/dòng; lưu số hóa đơn và chứng từ kế toán thực tế.
3. Công nợ được ghi cho đúng bên xuất hóa đơn S002, đúng company code và đúng 4.000.000 VND trong mô hình.
4. Lịch sử không có nhập kho hoặc hóa đơn trùng do chạy lại.
5. Lượng còn mở và GR/IR khớp phép tính, không có chênh lệch ngoài dự kiến.

Kết luận của ca là bước hóa đơn đã được khôi phục sau khi bổ sung dữ liệu chủ đúng phân đoạn. PO chưa hoàn tất toàn bộ vì còn lượng chưa nhận và lượng đã nhận chưa có hóa đơn theo dữ kiện. Không dùng việc ca này đạt để xác nhận mọi quy trình tại P200 đã sẵn sàng.

## 9. Báo cáo tiến độ bằng những chỉ số có mẫu số rõ ràng

Giả sử nhóm có ba tập theo dõi độc lập trong một ngày:

| Tập theo dõi | Kết quả | Tỷ lệ |
|---|---:|---:|
| Hoạt động cấu hình đã xác nhận hoàn thành | 10/12 | 83,33% |
| Đợt triển khai trong kế hoạch đã hoàn tất | 6/8 | 75% |
| Ca nghiệp vụ đã đạt trên hệ thống test | 3/5 | 60% |

Các tỷ lệ trả lời ba câu hỏi khác nhau. Không lấy trung bình ba tỷ lệ để tuyên bố “hệ thống sẵn sàng 72,78%”. Mỗi tập có đối tượng, trọng số và điều kiện hoàn thành khác nhau.

Một báo cáo hữu ích nên ghi cùng trạng thái:

- Phạm vi báo cáo, hệ thống và thời điểm chốt số liệu.
- Danh sách ngoại lệ còn mở, đối tượng bị ảnh hưởng và bước nghiệp vụ bị chặn.
- Người xử lý và bằng chứng cần có để đóng từng ngoại lệ.
- Ca đã đạt, ca chưa chạy và ca bị chặn; không gộp chưa chạy thành thất bại kỹ thuật.

Ví dụ: “P200 đã có tại test, luồng nhận hàng đạt. Hóa đơn cho bên xuất hóa đơn S002 đang chặn do thiếu dữ liệu C200; chủ dữ liệu đang bổ sung. Chưa xác nhận luồng thanh toán.” Câu này cho người ra quyết định biết rõ điều gì đã được kiểm chứng và việc nào còn phụ thuộc.

## 10. Các cách xử lý dễ làm mất dấu nguyên nhân

| Cách làm | Hệ quả điều tra | Cách làm có bằng chứng |
|---|---|---|
| Đánh dấu Completed để báo cáo hết đỏ | Tiến độ nhìn tốt hơn nhưng không chứng minh điều kiện nghiệp vụ | Giữ ngoại lệ và bằng chứng; cập nhật tiến độ theo quy ước dự án |
| Tạo plant/business partner khác để thử | Có thể sinh đối tượng trùng và đổi dữ kiện ca | Kiểm tra đối tượng cùng phân đoạn đang thiếu trước |
| Triển khai hoặc nhập lại liên tục | Khó gắn lỗi với một lần xử lý, có thể lặp phụ thuộc chưa sửa | Xác định hoạt động lỗi và nguyên nhân trước thao tác tiếp theo |
| Kết luận thiếu scope vì không thấy app | Bỏ qua quyền, bộ lọc hoặc sai hệ thống | Kiểm tra khả năng hỗ trợ, phạm vi và điều kiện truy cập riêng |
| Bỏ qua hậu xử lý vì nhập đã xong | Ca sử dụng nội dung chưa hoàn tất điều kiện cần | Theo dõi kết quả hậu xử lý liên quan đến đối tượng |
| Chạy lại toàn bộ luồng khi chỉ hóa đơn lỗi | Có thể tạo thêm nhập kho hoặc công nợ | Xác định chứng từ đã ghi và chạy lại bước chưa thành công |
| Đóng lỗi khi hết thông báo | Chưa chứng minh số lượng, giá trị và đối tượng hạch toán đúng | Đọc chứng từ, lịch sử và đối chiếu tác động |

Với trạng thái đặc biệt hoặc thao tác có thể thay đổi luồng xử lý, dùng hướng dẫn dành cho đúng phiên bản và loại đối tượng. Quyết định vận hành phải xuất phát từ nguyên nhân đã xác nhận, không chỉ từ mong muốn đưa một biểu tượng về màu xanh.

## 11. Bài tập tự thực hành

Các bài tập dưới đây độc lập với ca P200, trừ câu nào nhắc rõ ca đó. Không cộng dồn chứng từ hoặc số tiền giữa các câu.

### Bài 1: Trạng thái nào còn thiếu bằng chứng?

Một hoạt động CBC có trạng thái Completed. Deployment target đã kích hoạt thành công. Collection tại test đã nhập thành công; tại production chỉ thấy Forwarded. Người quản lý đề nghị xác nhận quy trình đã sẵn sàng cho production.

Hãy chỉ ra ít nhất ba bằng chứng còn cần trước khi đưa ra xác nhận nghiệp vụ tại production.

### Bài 2: Phân loại theo cặp khóa

Tại cùng hệ thống test và cùng thời điểm:

- Plant P300 tồn tại và quan hệ gán khớp thiết kế.
- Material M300 có dữ liệu chung nhưng thiếu dữ liệu cần dùng tại P300.
- Nhập kho báo lỗi liên quan M300/P300.

Nêu nhóm lỗi ưu tiên, đối tượng cần xử lý và một cách sửa không phù hợp.

### Bài 3: Tách quyền khỏi thiếu đối tượng

U1 không tìm thấy company code C300 trong một ứng dụng. U2 có quyền phù hợp tìm thấy C300 trong cùng ứng dụng, cùng hệ thống và cùng điều kiện tìm kiếm. Dữ liệu C300 đã được xác nhận có tồn tại.

Bạn sẽ kiểm tra tiếp điều gì? Vì sao chưa nên yêu cầu tạo lại C300?

### Bài 4: Đối chiếu lượng và giá trị

Một ca hàng tồn kho được định giá có PO 80 chiếc, giá 250.000 VND/chiếc. Đã nhập kho 50 chiếc và ghi hóa đơn thành công 30 chiếc với cùng đơn giá. Bỏ qua thuế, chênh lệch, trả hàng, xuất kho và các giao dịch khác.

Tính giá trị nhập kho, giá trị hóa đơn, GR/IR còn lại, lượng chưa nhận và lượng đã nhận chưa có hóa đơn. Nêu chiều Nợ/Có của số dư GR/IR do ca này tạo ra.

### Bài 5: In Progress có phải bị treo?

Lúc 10:00 và 10:15, staging đều hiển thị Activation in Progress. Trong khoảng đó, log có thêm nhiều hoạt động hoàn thành. Một thành viên đề nghị hủy staging ngay vì đã quá 15 phút.

Thông tin nào cho thấy chưa đủ căn cứ kết luận bị treo? Cần bổ sung dữ kiện gì trước khi chọn hành động vận hành?

### Bài 6: Đọc tỷ lệ tiến độ

Báo cáo có 9/10 hoạt động cấu hình hoàn thành và 2/4 ca nghiệp vụ đạt. Một người ghi “90% quy trình đã chạy tốt”.

Phát biểu đó sai ở đâu? Hãy viết lại thành hai câu có thể kiểm chứng.

### Bài 7: Bàn giao lỗi của ca P200

Dựa trên ca P200, viết một hồ sơ lỗi ngắn gồm đối tượng thiếu, nhóm lỗi, bằng chứng đã có, người cần xử lý và điều kiện đóng. Giải thích vì sao nhập kho thành công không đủ để kết luận hóa đơn phải ghi được.

## 12. Tự đối chiếu

### Đáp án gợi ý bài 1

Cần có kết quả nhập thực tế tại production và phần hậu xử lý liên quan; xác nhận đúng phiên bản chứa đối tượng cần dùng; kiểm tra thiết lập riêng, dữ liệu chủ và quyền tại production; sau đó có bằng chứng nghiệp vụ phù hợp với kế hoạch xác nhận đã duyệt. Trạng thái chuyển tiếp và tiến độ ở nguồn không đủ thay cho các bằng chứng đó.

### Đáp án gợi ý bài 2

Ưu tiên nhóm dữ liệu chủ thiếu theo tổ chức, cụ thể M300/P300. Nhóm dữ liệu material phối hợp chuyên gia nghiệp vụ kiểm tra và bổ sung dữ liệu cần dùng tại P300. Tạo plant P301 hoặc triển khai lại toàn bộ phạm vi khi chưa có bằng chứng lỗi ở các lớp đó là cách sửa không phù hợp. Sau sửa, kiểm tra lại bước nhập kho và các chứng từ thực tế được tạo.

### Đáp án gợi ý bài 3

Kiểm tra vai trò, giới hạn dữ liệu và quyền của U1 đối với thao tác cùng C300. Có thể đối chiếu thêm bộ lọc cá nhân được lưu nếu còn khác biệt. Ca đã cố định hệ thống và điều kiện tìm kiếm, đồng thời có bằng chứng C300 tồn tại; tạo lại đối tượng không giải quyết đúng khác biệt giữa U1 và U2.

### Đáp án gợi ý bài 4

- Giá trị nhập kho: `50 × 250.000 = 12.500.000 VND`.
- Giá trị hóa đơn: `30 × 250.000 = 7.500.000 VND`.
- GR/IR: Có `12.500.000 − 7.500.000 = 5.000.000 VND`.
- Lượng PO chưa nhận: `80 − 50 = 30 chiếc`.
- Lượng đã nhận chưa có hóa đơn: `50 − 30 = 20 chiếc`.

Số dư Có GR/IR tương ứng hàng đã nhận chưa có hóa đơn trong giả định ca. Không dùng 30 chiếc chưa nhận để giải thích số dư 5.000.000 VND này.

### Đáp án gợi ý bài 5

Log có thêm hoạt động hoàn thành là bằng chứng tiến triển dù trạng thái tổng thể chưa đổi. Cần biết loại staging, bước đang chạy, sự kiện mới nhất, lỗi hoặc yêu cầu thao tác còn chờ, cùng bối cảnh vận hành phù hợp. Thời gian 15 phút không phải ngưỡng chung để hủy. Phải xác định hành động được hỗ trợ cho đúng tình huống và tác động của nó.

### Đáp án gợi ý bài 6

90% là tỷ lệ hoàn thành hoạt động cấu hình theo bộ đếm đã cho; nó không đo tỷ lệ quy trình chạy tốt. Có thể viết: “Có 9/10 hoạt động cấu hình được xác nhận hoàn thành theo quy ước dự án. Có 2/4 ca nghiệp vụ đạt tại hệ thống và thời điểm báo cáo; hai ca còn lại cần được ghi rõ là chưa chạy, bị chặn hay đã thất bại.”

### Đáp án gợi ý bài 7

Đối tượng thiếu là dữ liệu kế toán của bên xuất hóa đơn S002 tại C200 trong test. Nhóm lỗi là dữ liệu chủ theo company code. Bằng chứng gồm thông báo chi tiết, kiểm tra phân đoạn S002/C200, trạng thái chặng triển khai liên quan và chứng từ nhập kho đã ghi. Chủ dữ liệu supplier cùng chuyên gia FI xác nhận, bổ sung dữ liệu phù hợp.

Đóng lỗi khi hóa đơn 40 chiếc ghi thành công cho S002 tại C200, tạo công nợ 4.000.000 VND, GR/IR còn Có 2.000.000 VND và không có chứng từ trùng. Nhập kho kiểm chứng một bước với các điều kiện của bước đó; bước hóa đơn còn cần dữ liệu của bên xuất hóa đơn và điều kiện kế toán riêng.

## 13. Phiếu kiểm tra trước khi xác nhận sẵn sàng

Dùng các câu hỏi sau cho chính đối tượng và quy trình đang xác nhận:

- Tôi đã ghi đúng workspace, hệ thống, tenant, release và thời điểm chưa?
- Phạm vi nghiệp vụ và cơ cấu tổ chức có khớp thiết kế của ca không?
- Tôi có đang đọc lần triển khai chứa đúng thay đổi không?
- Kích hoạt, chặng nhập và hậu xử lý liên quan đã có bằng chứng hoàn tất chưa?
- Thiết lập riêng tại đích, dữ liệu chủ theo tổ chức và quyền kiểm thử đã đủ chưa?
- Tôi đã xác định bước đầu tiên thất bại và các chứng từ đã thành công chưa?
- Giả thuyết lỗi chỉ rõ đối tượng, khóa và phép kiểm chứng chưa?
- Kết quả chạy lại có chứng từ, lượng, giá trị và đối chiếu phù hợp không?
- Phần còn mở có được giải thích bằng dữ kiện nghiệp vụ không?
- Kết luận của tôi có giới hạn đúng với phạm vi đã kiểm thử không?

Khi mỗi kết luận đều gắn với đối tượng, nơi quan sát và bằng chứng, nhóm có thể sửa đúng phần còn thiếu, bảo toàn kết quả đã thành công và biết rõ điều kiện cần đạt trước bước triển khai tiếp theo.
