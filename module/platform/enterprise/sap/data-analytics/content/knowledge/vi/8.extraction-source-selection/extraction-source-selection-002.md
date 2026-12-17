# Xác minh CDS có khả năng trích xuất trước khi thiết kế luồng

> **Trọng tâm bài học:** kiểm chứng một CDS có dùng được cho đúng đường trích xuất, chế độ tải và sản phẩm đích hay không trước khi thiết kế pipeline. **Nguyên tắc cốt lõi:** có tên trong danh mục, xem được dữ liệu và có cờ extraction là những bằng chứng khác nhau; chỉ chốt nguồn sau khi đối chiếu hợp đồng kỹ thuật với tập dòng nghiệp vụ qua chính kết nối dự kiến.

## Mục tiêu học tập

1. Phân biệt khả năng đọc CDS, khả năng extraction và khả năng cập nhật bằng delta trên một tuyến tích hợp cụ thể.
2. Thu thập bằng chứng về edition/release, trạng thái phát hành, annotation, hạt dữ liệu, khóa và chế độ tải.
3. Đối chiếu metadata nhìn từ hệ thống nguồn với đối tượng thực sự được consumer phát hiện.
4. Thiết kế phép thử initial, thay đổi dữ liệu, chạy lại và ngoại lệ mà tổng tiền bằng nhau vẫn không che được sai dòng.
5. Lập quyết định chọn nguồn có điều kiện, nêu rõ phần đã kiểm chứng và phần còn chặn triển khai.

## 1. Vì sao phải kiểm chứng nguồn trước khi vẽ luồng?

Một nhóm muốn lấy doanh số từ SAP S/4HANA vào SAP Datasphere, rồi xây báo cáo trong SAP Analytics Cloud. Nhóm tìm được CDS có đủ cột công ty, chứng từ và số tiền. Data preview hiện đúng vài hóa đơn nên nhóm lập tức vẽ lịch tải mỗi 15 phút.

Đến lúc hiện thực mới phát hiện đối tượng đó là một nguồn phục vụ truy vấn, không xuất hiện trong danh sách nguồn trích xuất của kết nối đã chọn. Một ứng viên khác tải được toàn bộ dữ liệu nhưng không cung cấp chế độ delta cần thiết trên tuyến này. Việc phải đổi nguồn lúc ấy không chỉ là sửa tên: khóa đích, quy tắc cập nhật, kiểm thử và kỳ vọng độ mới đều có thể thay đổi.

Đơn vị cần nghiệm thu không phải chỉ là `Tên_CDS`, mà là tổ hợp:

```text
Hệ thống + client + edition/release
+ CDS và phiên bản hợp đồng của nó
+ giao diện/cơ chế đọc
+ kết nối và danh tính tích hợp
+ consumer/đích
+ initial/delta mong muốn
+ phạm vi và ngữ nghĩa dữ liệu
```

Bài học tập trung vào quyết định **CDS này đã đủ căn cứ để được thiết kế làm nguồn hay chưa**. Không hướng dẫn cài connector, tạo tài khoản production, sửa CDS chuẩn SAP hoặc vận hành một subscription thật.

Trong bài:

- **Extraction-enabled:** đối tượng có khả năng trích xuất được công bố cho một ngữ cảnh sản phẩm.
- **Initial:** lấy tập dữ liệu ban đầu theo phạm vi đã chốt.
- **Delta:** chuyển những thay đổi theo cơ chế mà nguồn và consumer cùng hỗ trợ.
- **CDC:** một loại cơ chế ghi nhận thay đổi; không phải nhãn bảo đảm mọi connector đều đọc được.
- **Đủ điều kiện thử:** có căn cứ kỹ thuật để chạy một phép kiểm chứng được phép. Khác với đã nghiệm thu dữ liệu hay đã sẵn sàng production.

Các mã `ZEDU_*`, tên cột của fixture và nhãn quyết định dưới đây là thiết kế học tập. Chúng không khẳng định có sẵn trên hệ thống SAP của người đọc.

## 2. Tách các cổng kiểm chứng thay vì tìm một dấu tích duy nhất

### 2.1. Sáu cổng cho một quyết định chọn nguồn

| Cổng | Câu hỏi phải trả lời | Bằng chứng nên giữ | Không được suy diễn |
| --- | --- | --- | --- |
| G1 — Danh tính | Đang nói về đúng hệ thống, client, edition và release nào? | Hồ sơ kết nối cùng phiên bản nguồn, mốc kiểm tra | View có ở một hệ thống thì có ở mọi tenant |
| G2 — Hợp đồng | View được phát hành cho cách sử dụng đang xét không? Có bị thay thế không? | Trạng thái release, tài liệu view, điều kiện sử dụng | Chữ Released tự nó phê duyệt mọi giao diện |
| G3 — Extraction | Metadata extraction/delta của view nói gì? | Annotation, danh mục extraction, loại cơ chế delta | Preview đúng đồng nghĩa extraction được hỗ trợ |
| G4 — Tuyến đọc | Consumer cụ thể có phát hiện và dùng đúng object/mode không? | Connection, container, source object, load modes, schema | Hỗ trợ ODP ở một nơi đồng nghĩa mọi kết nối cùng hỗ trợ |
| G5 — Ngữ nghĩa | Hạt, khóa, tiền, ngày, phạm vi phù hợp chỉ tiêu không? | Contract dữ liệu và tập chứng từ đối chiếu | Extraction thành công đồng nghĩa doanh số đúng |
| G6 — Hành vi | Initial và các thay đổi quan trọng đã qua phép thử chưa? | Tập khóa, tiền từng dòng, log, phiên dữ liệu, quyết định | Tổng không đổi chứng minh không có thay đổi |

Đây là khung quyết định do bài xây dựng, không phải sáu trạng thái chuẩn của SAP. Một cổng có thể chặn trong khi những cổng trước đã đạt. Ghi rõ điều đó giúp tránh sửa nhầm tầng.

Ví dụ: G1–G3 đạt nhưng G4 không phát hiện view thì chưa được vẽ một luồng delta như thể nguồn đã sẵn sàng. Ngược lại, G4 nhìn thấy nguồn nhưng G5 phát hiện mỗi dòng là tổng theo tháng thì nguồn vẫn không đáp ứng yêu cầu truy về dòng chứng từ.

### 2.2. Bốn trạng thái quyết định có ích

- `ELIGIBLE_FOR_PROBE`: đủ điều kiện tiến hành phép thử giới hạn đã được phép.
- `VERIFIED_FOR_SCOPE`: phép thử đã đạt trong phạm vi, phiên bản và thời điểm ghi trên hồ sơ.
- `BLOCKED`: thiếu điều kiện hay bằng chứng cần thiết; nêu chủ xử lý và phép thử lại.
- `NOT_FIT_FOR_ROUTE`: không phù hợp với tuyến/chế độ hoặc yêu cầu hiện tại; không đồng nghĩa đối tượng vô dụng trong mọi bối cảnh.

Không ghi `PASS` chung cho cả hồ sơ khi chỉ mới kiểm tra được một annotation. Nếu bảng trạng thái ngắn không thể giải thích điều kiện, thêm một câu kết luận ngay bên cạnh.

## 3. Tìm và đọc metadata của CDS đúng cách

### 3.1. Bắt đầu bằng danh tính và tài liệu đúng phiên bản

Ghi tối thiểu:

```text
SourceSystem: ERP_EDU_01
Client: 100
Edition: SAP S/4HANA on-premise
Release: 2023 FPS02, theo giả định môi trường học tập
Consumer: SAP Datasphere, standard space
Route: replication flow qua kết nối SAP S/4HANA On-Premise
Object family: extraction-enabled ABAP CDS, ABAP Pipeline Engine
Required mode: Initial and Delta
Business scope: dòng chứng từ mô phỏng, công ty 1000 và 2000
```

Đây là **giả định để thiết kế bài thử**, không phải kết quả kiểm kê một hệ thống thật. Khi áp dụng, thay bằng phiên bản và cấu hình đã đọc được từ môi trường được phép.

SAP công bố điều kiện replication theo phiên bản nguồn và các release/security note tương ứng. Vì vậy, ghi mỗi “S/4HANA” chưa đủ để đánh giá tương thích. Nhóm kỹ thuật cần xác nhận các prerequisite áp dụng cho nguồn của mình, không tự sao chép kết luận từ hệ thống mới hơn. Xem [SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html).

Một tài liệu yêu cầu đăng nhập SAP for Me mà người đánh giá chưa đọc được phải được ghi là bằng chứng còn thiếu. Tên một SAP Note hoặc phần preview của KBA không đủ để nhận rằng đã kiểm chứng toàn bộ điều kiện trong tài liệu đó.

### 3.2. Dùng View Browser như điểm tìm kiếm, không như giấy nghiệm thu

Với edition và quyền phù hợp, mở View Browser để tìm đúng tên CDS và xem thuộc tính, annotation, trạng thái sử dụng. Bộ lọc **Data Extraction-Enabled Views** hỗ trợ thu hẹp danh sách theo điều kiện extraction và trạng thái được mô tả trong phiên bản ứng dụng. Điều này hữu ích hơn việc chỉ tìm theo chữ “Sales” hay “Journal”. Xem [SAP Help — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html).

Khi lưu bằng chứng, giữ cả:

1. Tên entity chính xác và hệ thống đã tra cứu.
2. Tên hiển thị cùng mục đích nghiệp vụ.
3. Trạng thái release và giới hạn sử dụng cần xác minh.
4. Thuộc tính/annotation extraction, loại delta nếu có.
5. Những đầu vào bắt buộc, bộ lọc cố định và field khóa.
6. Mốc thời gian cùng phiên bản tài liệu tham chiếu.

Ảnh chụp chỉ có một dòng tên view thiếu ngữ cảnh không đủ để người khác tái hiện quyết định. Không dùng việc một người mở được ứng dụng làm bằng chứng tài khoản tích hợp cũng đọc được cùng dữ liệu.

### 3.3. Dùng danh mục extraction để kiểm tra chéo

SAP cung cấp CDS `I_DataExtractionEnabledView` nhằm tra cứu những view có khả năng extraction, thông tin release và khả năng CDC được công bố. Ví dụ các thuộc tính có thể quan tâm gồm `DataExtractionViewName`, `IsSAPReleasedView` và `DeltaChgDataCaptureIsSupported`; đối chiếu schema thực tế của release trước khi viết truy vấn. Xem [CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html).

Ví dụ ý tưởng tra cứu bằng ABAP SQL trong môi trường có đối tượng và quyền phù hợp:

```abap
" Minh họa đọc metadata; không tạo hay sửa nguồn extraction.
SELECT FROM I_DataExtractionEnabledView
  FIELDS DataExtractionViewName,
         IsSAPReleasedView,
         DeltaChgDataCaptureIsSupported
  WHERE DataExtractionViewName = @lv_cds_name
  INTO TABLE @DATA(extraction_catalog).
```

`lv_cds_name` phải chứa đúng tên entity đã xác minh. Đừng thay nó bằng SQL view name hay business label chỉ vì hai tên trông gần giống. Nếu môi trường dùng giao diện tra cứu khác, giữ cùng nội dung bằng chứng, không bắt buộc chạy đoạn mã này.

Cần phân biệt:

- `IsSAPReleasedView` là một thông tin trong danh mục, không tự thay thế việc xem hợp đồng release phù hợp.
- Khả năng CDC trong danh mục không chứng minh mọi consumer hỗ trợ cùng cách tiêu thụ.
- Không thấy bản ghi cần điều tra theo release, tên đối tượng, phạm vi danh mục và tuyến đọc. Chưa đủ cơ sở kết luận “SAP không có dữ liệu này”.

Danh mục rỗng và dữ liệu nghiệp vụ rỗng là hai vấn đề khác nhau. Đừng dùng một tập chứng từ không có giao dịch để giải thích việc metadata nguồn không xuất hiện.

### 3.4. Đọc annotation với câu hỏi rõ ràng

Với nguồn ABAP CDS theo tuyến extraction đang xét, một bằng chứng nền tảng là:

```text
@Analytics.dataExtraction.enabled: true
```

Nếu yêu cầu delta theo CDC, xem khai báo cơ chế và mapping tương ứng, chẳng hạn họ annotation:

```text
Analytics.dataExtraction.delta.changeDataCapture.automatic
Analytics.dataExtraction.delta.changeDataCapture.mapping
```

SAP phân biệt suy luận mapping tự động cho những trường hợp đơn giản với mapping cần chỉ rõ khi mô hình phức tạp hơn. Không bật `automatic` theo thói quen cho mọi join. Phải xét các bảng nguồn, khóa và khả năng hỗ trợ của cấu trúc view. Xem [SAP — Analytics Annotations](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/c2dd92fb83784c4a87e16e66abeeacbd.html?version=202110.002).

Các dòng trên là **dấu hiệu cần kiểm tra**, không phải bản vá để dán vào view chuẩn SAP. Không sửa annotation hay tạo wrapper chỉ để làm view xuất hiện rồi nhận rằng nguồn đã được hỗ trợ. Một view tự tạo phải đi qua quy trình phát triển và giới hạn của edition tương ứng.

Đặc biệt với key-user extensibility trong Public Edition, có scenario **Data Extraction** của Custom CDS Views với quy tắc nguồn và phạm vi riêng. Không áp một cách làm từ ADT/on-premise sang ứng dụng này. Xem [SAP S/4HANA Cloud — Data Extraction](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2f8f8f549ab4472b97b7f90a0ee28291.html).

### 3.5. Kiểm chứng lại từ phía consumer

Trên tuyến SAP S/4HANA On-Premise → SAP Datasphere được dùng trong bài, tài liệu kết nối phân biệt replication flow với các khả năng remote table. Với nhánh replication flow, kiểm tra view trong container `CDS_EXTRACTION`, điều kiện extraction và release theo tài liệu tuyến đó; không lấy cấu hình remote table qua ODP thay cho kết luận của nhánh này. Xem [SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a49a1e3cc50f4af89711d8306bdd8f26.html).

Ở nhánh CDS extraction của kết nối này, tài liệu nêu điều kiện C1-released cùng extraction-enabled. C1 không thay cho kiểm tra đúng đối tượng, consumer và mode thực tế.

Lập một dòng đối chiếu hai phía:

| Nguồn khai báo | Consumer quan sát | Kết luận tiền kiểm |
| --- | --- | --- |
| Extraction có, cơ chế phù hợp, release phù hợp | Đúng object, đúng schema, có chế độ cần dùng | Đủ điều kiện cho phép thử dữ liệu, chưa tự động ký nghiệm thu |
| Extraction có | Không tìm thấy object/container | Chặn ở discovery; kiểm tra đúng tuyến, prerequisite, quyền, metadata |
| Delta có trong mô tả nguồn | Consumer chỉ cung cấp initial | Chưa đạt yêu cầu delta trên tuyến hiện tại |
| Object xuất hiện | Schema thiếu field khóa hoặc tiền | Chặn thiết kế mapping; không tự bù khóa hay đơn vị |

Replication flow hiện có giới hạn đối với input parameter. Một CDS cần tham số đầu vào không trở thành nguồn phù hợp chỉ vì người dùng preview đã tự nhập giá trị; kiểm tra giới hạn sản phẩm trước khi chọn đường này. Xem [Creating a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/25e2bd7a70d44ac5b05e844f9e913471.html).

Nếu cần đổi sang ABAP SQL service hoặc giao diện khác, mở một quyết định tuyến đọc mới. Không giữ nguyên nhãn “đã kiểm chứng extraction” rồi coi mọi đặc tính delta, quyền và khóa tự chuyển sang tuyến mới.

## 4. Phân biệt full, delta và cập nhật đúng nghĩa nghiệp vụ

### 4.1. Full-only không phải nguồn hỏng

Một nguồn chỉ có initial có thể phù hợp cho danh mục nhỏ hay snapshot định kỳ được chấp nhận. Nó không phù hợp với yêu cầu đã chốt là cập nhật thay đổi theo chế độ delta cụ thể nếu chưa có phương án được duyệt.

Trước khi chấp nhận tải toàn bộ thay thế delta, phải làm rõ:

- Tổng lượng dữ liệu và cửa sổ tải có đáp ứng độ mới không?
- Tập mới có được công bố nhất quán, tránh người đọc thấy dữ liệu đang thay dở không?
- Xóa/mất bản ghi được nhận biết theo quy tắc nào?
- Nếu tải mới thất bại thì báo cáo dùng phiên nào và hiển thị độ cũ ra sao?
- Chi phí và tải lên nguồn đã được đánh giá chưa?

Bài không giả định câu trả lời luôn là có. Đổi yêu cầu tải là thay đổi thiết kế cần có lý do, không phải chỉnh nhãn cho ca kiểm thử từ đỏ thành xanh.

### 4.2. Có dấu thời gian chưa đủ để nhận là delta

Một trường `LastChangedAt` có thể hữu ích nhưng không chứng minh rằng:

- Nó đổi khi mọi dữ liệu ảnh hưởng đầu ra thay đổi.
- Nó bao quát thay đổi ở các bảng join.
- Nó giải quyết việc dòng bị xóa hay ra khỏi tập lọc.
- Ranh giới thời gian không gây mất dòng cùng timestamp.
- Consumer sẽ dùng nó như cơ chế delta được hỗ trợ.

ODP cho ABAP CDS có tài liệu riêng về các annotation delta theo phần tử. Điều đó không cho phép suy rằng mọi replication flow đều tiêu thụ được mọi cơ chế delta của ODP. Phải đối chiếu nguồn, runtime và đích cụ thể. Xem [Information About Data Transfer via ODP from ABAP CDS Views](https://help.sap.com/docs/SAP_NETWEAVER_750/ccc9cdbdc6cd4eceaf1e5485b1bf8f4b/af11a5cb6d2e4d4f90d344f58fa0fb1d.html).

Đừng dùng quy tắc “không có cờ CDC thì chắc chắn không có delta ở đâu cả”. Kết luận đúng hẹp hơn: **chưa có bằng chứng cho cơ chế delta mà tuyến đang xét yêu cầu**.

### 4.3. Hành vi cập nhật phải được đo ở trạng thái đích

Có ít nhất ba nghĩa khác nhau:

1. **Thêm dòng nghiệp vụ mới:** một credit note có số tiền âm là một chứng từ mới hợp lệ.
2. **Thay giá trị một dòng đang tồn tại:** cùng khóa nhưng số tiền hoặc thuộc tính đổi.
3. **Xóa bản ghi thử nghiệm:** khóa không còn thuộc trạng thái nguồn theo thiết kế phép thử.

Không coi cả ba là những số tiền có thể `SUM` thêm vào bảng đích. Cũng không coi dòng âm là lệnh xóa. Định dạng change event và cách áp dụng phải theo runtime thực tế; bài chỉ quy định **trạng thái nghiệp vụ cuối cùng mong đợi**, không bịa tên operation code của sản phẩm.

Với chứng từ thật có quy định bất biến, không tạo phép thử bằng cách xóa hóa đơn hay sửa bút toán đã ghi sổ. Dùng dữ liệu mô phỏng hoặc đối tượng kiểm thử có thể thay đổi được phép; với quy trình thật, dùng nghiệp vụ điều chỉnh/hủy hợp lệ.

## 5. Ví dụ hoàn chỉnh: chọn CDS bằng hồ sơ tiền kiểm có thể bác bỏ

### 5.1. Yêu cầu và bốn ứng viên

Nhóm cần một bảng trạng thái hiện tại ở cấp dòng cho hai công ty, đủ khóa để giải thích báo cáo. Kết quả cần theo kịp thay đổi qua initial và delta của tuyến đã mô tả ở mục 3.1. Mục tiêu cập nhật 15 phút là yêu cầu học tập cần đo, không phải SLA mặc định của SAP.

Bảng dưới là **metadata giả lập do bài đặt ra**, không mô tả các view chuẩn SAP:

| Ứng viên | Quan sát tại nguồn | Quan sát qua consumer dự kiến | Quyết định |
| --- | --- | --- | --- |
| A — `ZEDU_SalesQuery` | Phục vụ phân tích; preview có số; không có bằng chứng extraction cho tuyến này | Không xuất hiện như nguồn CDS extraction cần dùng | Không chọn A cho luồng này; số preview đúng chưa giải quyết khả năng trích xuất |
| B — `ZEDU_SalesSnapshot` | Đủ field, nguồn được phê duyệt trong mô hình bài; chỉ initial theo metadata đã xác minh | Chỉ initial khả dụng | Không đạt yêu cầu delta hiện tại; có thể đánh giá thiết kế snapshot riêng nếu nghiệp vụ đồng ý |
| C — `ZEDU_SalesItemDEX` | Extraction và release phù hợp tuyến; CDC mapping được kỹ thuật xác nhận trên mô hình thử | Phát hiện đúng object, đủ field, có Initial and Delta | `ELIGIBLE_FOR_PROBE`; phải qua bộ kiểm thử bên dưới |
| D — `ZEDU_SalesAtDate` | Có dữ liệu nhưng bắt buộc tham số ngày khi đọc | Không phù hợp giới hạn input parameter của replication flow đang dùng | `NOT_FIT_FOR_ROUTE`; không giả lập việc truyền tham số bằng sửa tên filter |

Ở một dự án thật, từng ô “đã xác minh” cần bằng chứng nguồn tương ứng. Nếu chỉ đang đọc bài, kết luận là tính đúng của thiết kế thử nghiệm, không phải tuyên bố đã truy cập tenant.

### 5.2. Contract dữ liệu của ứng viên C

- Hạt: một dòng chứng từ bán hàng **mô phỏng** trong một hệ thống/client/công ty/năm.
- Khóa: `SourceSystem + Client + CompanyCode + FiscalYear + Document + Item`.
- Tất cả dòng ở phạm vi bài có `Currency = VND`; `SignedAmount` là số tiền có dấu đã lưu, không quy đổi trong phép thử.
- Các số ở bảng trình bày theo **triệu VND** để dễ kiểm bằng tay; cột tiền nguồn/đích dùng VND. Ví dụ 100 trong bảng là `100000000 VND`, không phải 100 VND.
- Phạm vi nguồn tích hợp được phê duyệt: công ty 1000 và 2000. Tài khoản thử chỉ đọc công ty 1000 không phải tài khoản thay thế để nghiệm thu toàn phạm vi này.
- `CustomerName` là thuộc tính được đưa ra đầu ra theo contract. Phép thử sửa text phải xác nhận trường này cập nhật đúng hoặc ghi hạn chế rõ ràng.
- R07 là dòng `TEST_ONLY`, được phép xóa trong đối tượng mô phỏng. Không có quyền xóa chứng từ thật được suy ra từ bài.
- T0/T1 là hai snapshot kiểm chứng đã chốt sau khi giao dịch thử hoàn tất. Không so snapshot T0 của nguồn với trạng thái T1 của đích.

### 5.3. Fixture tại T0

Tất cả dòng có `SourceSystem = ERP_EDU_01`, `Client = 100`, `FiscalYear = 2026`. Cột ID chỉ giúp đọc bảng; không thay khóa nghiệp vụ.

| ID | CompanyCode | Document | Item | Customer | SignedAmount — triệu VND | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | 1000 | 900001 | 001 | C01 | 100 | Tên khách tại T0 là An Phú |
| R02 | 1000 | 900001 | 002 | C02 | 60 | Sẽ thử cập nhật cùng khóa |
| R03 | 1000 | 900002 | 001 | C03 | -20 | Dòng âm nghiệp vụ hợp lệ |
| R04 | 2000 | 900001 | 001 | C04 | 80 | Trùng Document/Item với R01 nhưng khác công ty |
| R05 | 1000 | 900003 | 001 | C05 | 30 | Cùng R06 tạo cặp triệt tiêu |
| R06 | 1000 | 900004 | 001 | C05 | -30 | Vẫn phải tồn tại dù cặp cộng bằng 0 |
| R07 | 1000 | 999999 | 001 | C06 | 10 | TEST_ONLY, không phải hóa đơn thật |

Kết quả chuẩn T0:

```text
Số dòng / số khóa đầy đủ khác nhau: 7 / 7
Tập ID: R01 R02 R03 R04 R05 R06 R07
Tổng dương: 100 + 60 + 80 + 30 + 10 = 280 triệu VND
Tổng âm: -20 - 30 = -50 triệu VND
Tổng ròng: 230 triệu VND = 230000000 VND
Công ty 1000: 150 triệu VND, 6 dòng
Công ty 2000:  80 triệu VND, 1 dòng
```

Nếu bỏ CompanyCode khỏi khóa, R01 và R04 xung đột. Nếu bỏ hai dòng R05/R06, tổng vẫn 230 nhưng chỉ còn năm dòng. Không nghiệm thu bằng tổng ròng duy nhất.

### 5.4. Bốn thay đổi giữa T0 và T1

Thực hiện trên đối tượng mô phỏng, trong môi trường được phép. Đợi đạt mốc dữ liệu đã chốt trước khi so.

| Thay đổi | Trạng thái nguồn T1 mong đợi | Tác động tiền so với T0 |
| --- | --- | --- |
| U1 | R02 giữ nguyên khóa, tiền từ 60 thành 75 triệu VND | +15 triệu |
| I1 | Thêm R08: công ty 1000, năm 2026, chứng từ 900005, item 001, khách C07, tiền -5 triệu VND | -5 triệu |
| D1 | Xóa duy nhất dòng mô phỏng TEST_ONLY R07 | -10 triệu |
| M1 | Đổi tên C01 của R01 từ An Phú thành An Phú Mới trong đường dữ liệu thuộc contract | 0 |

Trạng thái đích sau khi đã tiêu thụ đầy đủ đến T1 phải là:

```text
Tập ID: R01 R02 R03 R04 R05 R06 R08
R02: 75000000 VND, chỉ một khóa
R07: không còn trong bảng trạng thái hiện tại
R08: -5000000 VND, là một dòng nghiệp vụ mới
R01.CustomerName: An Phú Mới

Số dòng / số khóa khác nhau: 7 / 7
Tổng dương: 100 + 75 + 80 + 30 = 285 triệu VND
Tổng âm: -20 - 30 - 5 = -55 triệu VND
Tổng ròng: 230 triệu VND
Cầu nối ròng: +15 - 5 - 10 = 0
```

**Cùng số dòng và cùng tổng ròng không có nghĩa delta đã chạy đúng.** Một đích đứng yên ở T0 vẫn có bảy dòng và 230 triệu. Chỉ tập khóa, tiền R02 và text R01 mới phân biệt được trạng thái cũ với trạng thái mới.

Trong hồ sơ ghi rõ M1 là một yêu cầu kiểm thử đối với field được xuất. Nếu mô hình chỉ xuất mã khách, không xuất text, thiết kế riêng việc cập nhật text ở dimension là một lựa chọn khác. Không nhận trường text đã đồng bộ khi thực chất nó không thuộc tuyến đang thử.

### 5.5. Từ dấu hiệu lỗi tới nguyên nhân cần khoanh vùng

| Quan sát giả lập | Điều đã biết | Điều cần kiểm tra tiếp | Quyết định |
| --- | --- | --- | --- |
| T1 vẫn đúng bảy dòng, 230 triệu nhưng có R07, thiếu R08, R02 còn 60 | Đích còn trạng thái T0 | Mốc tiêu thụ, trạng thái subscription/job, điều kiện chọn, log nguồn–đích | FAIL cập nhật, dù tổng khớp |
| R02 xuất hiện thêm một dòng 75 thay vì thay giá trị 60 | Sai áp dụng thay đổi hoặc sai khóa | Khóa đích, mapping, semantics event | FAIL, không chữa bằng DISTINCT tùy ý |
| Có R08 nhưng R07 vẫn còn | Insert chạy chưa chứng minh delete | Khả năng/đường truyền delete, phạm vi thử, trạng thái áp dụng | FAIL trạng thái hiện tại |
| Tiền đúng T1, text R01 còn cũ | Money delta không đủ bao quát đầu ra | Mapping CDC ở bảng liên quan hoặc thiết kế dimension text | FAIL field text trong contract hiện tại |
| T0 có tám dòng và 330 triệu | Có thêm 100 triệu so với chuẩn | Join text làm R01 nhân đôi, ví dụ chưa khóa ngôn ngữ | FAIL hạt dữ liệu |
| T0 có năm dòng nhưng 230 triệu | R05/R06 bị mất, số tiền bù nhau | Bộ lọc trạng thái, join làm mất dòng | FAIL tính đầy đủ |

Các quan sát trong bảng là ví dụ học tập để luyện kết luận, không phải log một lần chạy SAP thực tế.

## 6. Chạy phép thử nhỏ và giữ bằng chứng đúng tầng

### 6.1. Quy trình trước khi giao việc thiết kế luồng chính

```mermaid
flowchart TD
    A["Chốt yêu cầu và tuyến đọc"] --> B["Ghi edition release và danh tính"]
    B --> C["Kiểm tra release và extraction metadata"]
    C --> D{"Nguồn có căn cứ phù hợp?"}
    D -- "Chưa" --> X["Ghi BLOCKED hoặc không phù hợp tuyến"]
    D -- "Có" --> E["Đối chiếu discovery schema và load mode"]
    E --> F{"Consumer dùng được đúng mode?"}
    F -- "Không" --> X
    F -- "Có" --> G["Initial trên fixture được phép"]
    G --> H["Kiểm khóa tiền quyền và snapshot"]
    H --> I["Thử thay đổi và chạy lại"]
    I --> J["Ký phạm vi đã chứng minh và ghi hạn chế"]
```

Bước thực hiện cụ thể:

1. **Đóng băng câu hỏi nghiệp vụ.** Cần dòng hay tổng, tiền đã ghi hay tiền quy đổi, phạm vi công ty nào, độ mới bao nhiêu?
2. **Ghi tổ hợp nguồn–đích.** Dùng tên connection thực và phiên bản đã xác nhận; không lưu mật khẩu/token trong hồ sơ bài thử.
3. **Kiểm chứng các cổng metadata.** Lưu những giá trị quan trọng, không chỉ nhãn “đã xem”.
4. **Đối chiếu schema consumer.** Giữ nguyên field khóa, currency reference, dấu và kiểu dữ liệu có ảnh hưởng đến kết quả.
5. **Chạy initial giới hạn theo quy trình được phê duyệt.** Không tự tạo subscription hoặc full load production chỉ để thử khả năng.
6. **So T0.** Kiểm count, tập khóa, giá trị theo khóa, tổng dương/âm/ròng và nhóm công ty.
7. **Tạo các biến đổi được phép và so T1.** Chờ mốc cập nhật rõ ràng; không suy từ việc job có màu xanh.
8. **Thử đọc/chạy lại theo cơ chế runtime.** Trạng thái đích không thêm lần nữa các dòng đã áp dụng. Không tự reset queue hay xóa subscriber để sửa số.
9. **Thử ngoại lệ độc lập.** Thiếu khóa, lỗi quyền, thay đổi schema hay phạm vi bị đổi cần có kết quả mong đợi.
10. **Bàn giao quyết định có giới hạn.** Đủ thiết kế luồng cho phạm vi nào, còn đo runtime gì, ai xác nhận hạn chế nào?

### 6.2. Mã giả kiểm chứng dữ liệu

Mã sau mô tả logic kiểm, không phải API của SAP. `expected` là fixture do người kiểm thử tính độc lập, `actual` là trạng thái đích tại cùng mốc.

```text
require same_source_scope(expected, actual)
require same_snapshot_boundary(expected, actual)
require all_required_columns_present(actual)
require every_key_is_complete(actual)
require count(actual) == count(distinct full_business_key(actual))

missing_keys = expected.keys - actual.keys
extra_keys   = actual.keys - expected.keys
require missing_keys is empty
require extra_keys is empty

for each full_key in expected.keys:
    require actual[full_key].Currency == expected[full_key].Currency
    require actual[full_key].SignedAmount == expected[full_key].SignedAmount
    require actual[full_key].CustomerName == expected[full_key].CustomerName

require grouped_signed_totals(actual) == grouped_signed_totals(expected)
```

`same_snapshot_boundary` không có nghĩa nguồn và đích được đọc cùng một giây bất kỳ. Nó yêu cầu một ranh giới dữ liệu có thể giải thích: những thay đổi nào đã commit và phải được bao hàm trong phiên được đối chiếu.

Trên dữ liệu tiền thực, so ở precision/scale và quy tắc làm tròn đã chốt. Fixture ở đây dùng VND nguyên nên kỳ vọng chính xác; không cần thêm tolerance để che sai dòng.

### 6.3. Quyền của người thử và quyền của luồng là hai hồ sơ

ABAP CDS có cơ chế DCL cho quyền đọc; tài liệu ABAP SQL cũng nêu giới hạn kế thừa quyền khi entity được bọc. Do đó, không suy quyền hiệu lực của đường extraction chỉ từ một data preview của người dùng nghiệp vụ. Cần xác minh cơ chế bảo vệ thực sự của giao diện và danh tính chạy luồng. Xem [ABAP CDS — Access Control](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-access-control?version=classic_2025).

Trong fixture:

- Danh tính tích hợp được phê duyệt đọc hai công ty để dựng kho dữ liệu chung: T0/T1 đều kỳ vọng 230 triệu, bảy dòng nhưng khác nội dung như đã nêu.
- Người dùng báo cáo U1000 chỉ được xem công ty 1000: T0 có sáu dòng, 150 triệu; T1 cũng sáu dòng, 150 triệu nhưng thay R07 bằng R08, đổi tiền R02 và text R01.
- Người dùng U1000 không được nhận chứng từ R04 của công ty 2000 qua bảng, export hay chi tiết lỗi. Báo cáo không tự hiện tổng hai công ty để “giúp khớp nguồn”.

Khi dữ liệu đã được sao chép, phải thiết kế quyền ở tầng đích thích hợp. Không mặc định quyền xem ứng dụng nguồn tự động đi theo mọi bản sao. Một bản export phục vụ đối chiếu chỉ được chia sẻ cho người được phép thấy cả những dòng bên trong nó.

### 6.4. Phiếu bàn giao đã điền cho bài thử

```text
Dossier: CDS-PROBE-02-V1
Candidate: ZEDU_SalesItemDEX (đối tượng mô phỏng)
Source / client: ERP_EDU_01 / 100
Assumed source edition/release: SAP S/4HANA on-premise 2023 FPS02
Consumer / route: SAP Datasphere standard space / replication flow
Scope: 1000 + 2000; SignedAmount VND; full business key 6 thành phần
Required behavior: initial, cập nhật cùng khóa, thêm dòng âm, xóa TEST_ONLY,
                   cập nhật field text thuộc contract, chạy lại không nhân dòng

T0 expected: 7 keys, positive 280m, negative -50m, net 230m VND
T1 expected: 7 keys, positive 285m, negative -55m, net 230m VND
T1 changed keys: R02 updated; R07 absent; R08 present; R01 text changed
Decision for fixture design: đủ tiêu chí để kiểm chứng ứng viên C
Decision for a real SAP deployment: chưa được xác nhận bởi bài viết này
Required actual evidence: metadata, connection/schema, run IDs, mốc dữ liệu,
                         tập khóa và so dòng thực, quyền, độ mới và tải nguồn
```

Bốn lý do thiết kế quan trọng:

1. **Chốt tuyến đọc trước khi xem cờ.** Như vậy nhóm không đánh tráo hỗ trợ của một consumer với consumer khác.
2. **Giữ khóa đầy đủ và cặp tiền–đơn vị.** R01/R04 chứng minh số chứng từ không đủ; khóa sai làm hỏng cả initial và cập nhật.
3. **Chọn delta ròng bằng 0 làm bẫy.** Đích đứng yên cũng đạt count/tổng, buộc phép thử kiểm nội dung thực sự.
4. **Thử field ngoài số tiền và nhánh lỗi.** Một pipeline có thể tính tiền đúng nhưng không duy trì đúng bộ dữ liệu mà báo cáo sử dụng.

Nhánh ngoại lệ: nếu consumer không có chế độ delta yêu cầu dù metadata nguồn ghi có khả năng liên quan, hồ sơ dừng tại G4, không chạy “delta giả” bằng cách append một lần full load. Nếu thiếu một trường khóa sau import, không tự ghép số thứ tự tạm thời để qua kiểm tra; giữ `BLOCKED` tới khi contract và schema được giải quyết.

### 6.5. Cổng nghiệm thu đầu-cuối và quyết định đã điền

Bảng sau tiếp nối hồ sơ `CDS-PROBE-02-V1`. Tất cả quan sát là **giả lập để luyện cách ký kết luận**, không phải log đã chạy trên SAP. Mỗi cổng dùng đúng snapshot và danh tính ghi trong điều kiện; các ca lỗi không được gộp vào phiên chuẩn T1.

| Cổng | Given — điều kiện | When — thao tác | Then — quan sát giả lập và kết luận |
| --- | --- | --- | --- |
| P1 — đủ điều kiện thử | Ứng viên C trên nguồn/client và tuyến ở mục 3.1; bằng chứng G1–G4 được nhóm kỹ thuật xác nhận trong tình huống học tập | Đối chiếu tên entity, schema, khóa và mode hai phía | Đúng object, đủ sáu thành phần khóa, có Initial and Delta: ELIGIBLE_FOR_PROBE. Chưa ký dữ liệu đúng hay SLA 15 phút. |
| P2 — initial | Fixture T0; danh tính tích hợp được phép hai công ty | Đọc trạng thái đích tại ranh giới T0 đã chốt | Đủ R01–R07, 7 dòng/7 khóa, dương 280, âm -50, ròng 230 triệu VND; R01/R04 riêng khóa: PASS initial của fixture. |
| P3 — thay đổi nghiệp vụ | T0 đã đạt; U1/I1/D1/M1 đã hoàn tất ở nguồn, consumer được xác nhận tiêu thụ tới T1 | So tập khóa và từng field, không chỉ tổng | Đủ R01/R02/R03/R04/R05/R06/R08; R02 = 75 triệu, R07 vắng, R08 = -5 triệu; R01 là An Phú Mới; dương 285, âm -55, ròng 230: PASS trạng thái T1. |
| P4 — bắt lỗi field text | Ca độc lập bắt đầu từ T0; tiền ở đích đã đạt T1 nhưng tên R01 vẫn An Phú | So CustomerName thuộc contract | FAIL field text dù tiền và count khớp; giao nhóm mô hình kiểm mapping bảng liên quan hoặc đề xuất thiết kế dimension riêng. Không tự loại field khỏi tiêu chí sau khi thử lỗi. |
| P4-R — kiểm lại sau sửa | Nhóm kỹ thuật đã sửa đường cập nhật text trong mô hình thử, giữ nguyên phạm vi/contract; có run mới tới cùng trạng thái nguồn T1 | Chạy lại kiểm tra P3 và kiểm khóa duy nhất | R01 là An Phú Mới, mọi amount/khóa vẫn như P3, 7 dòng/7 khóa và 230 triệu: PASS phần đã sửa. Lưu cả bằng chứng lỗi và retest, không chép đè log cũ. |
| P5 — chạy lại và quyền | Đích đã đạt T1; danh tính tích hợp và U1000 được kiểm riêng | Lặp đọc/cơ chế chạy lại được hỗ trợ, rồi thử bảng và export dưới U1000 | Đích tích hợp vẫn 7 khóa/230 triệu; U1000 chỉ R01/R02/R03/R05/R06/R08, 6 khóa/150 triệu, không R04 hay chi tiết lỗi ngoài quyền: PASS đúng phạm vi quan sát. |
| P6 — nhánh không đủ mode | Ca độc lập dùng B, hoặc consumer của C không còn cung cấp delta cần dùng | Yêu cầu phê duyệt thiết kế giữ nguyên Initial and Delta | BLOCKED tại G4; ghi phần thiếu và chủ xử lý. Quy trình từ chối đạt nếu chặn đúng, nhưng nguồn chưa đạt yêu cầu delta; không append full load để giả kết quả. |

**Kết luận mẫu:** sau khi P1–P3, P4-R và P5 đạt trong tình huống thử, ứng viên C được ghi `VERIFIED_FOR_SCOPE` cho contract, bộ chứng từ và tuyến đã nêu; P4 được đóng bằng retest có bằng chứng. Chưa dùng kết luận fixture để nhận đã đáp ứng độ mới, tải nguồn hay điều kiện production. Trên hệ thống thật, người xác nhận metadata chịu trách nhiệm G1–G4, người đối chiếu nghiệp vụ chịu trách nhiệm khóa/field/số tiền và người phụ trách quyền xác nhận phạm vi bản sao; những chữ ký này không thay thế log và phép đo thực tế còn thiếu.

## 7. Ma trận nghiệm thu tiền kiểm nguồn

Các ca độc lập bắt đầu lại từ điều kiện ghi trong cột đầu vào. Chỉ T03–T06 là những quan sát khác nhau của cùng phiên T1 chuẩn; không cộng các delta của các biến thể lỗi.

| Ca | Điều kiện/thao tác | Kết quả mong đợi | Bằng chứng trọng yếu |
| --- | --- | --- | --- |
| T01 | Tra cứu metadata trên đúng nguồn/client và release đã chốt | Đúng tên entity, trạng thái và cơ chế được ghi nhận; thiếu bằng chứng thì BLOCKED | Hồ sơ danh tính và metadata |
| T02 | Initial của C tới T0 | Bảy khóa, 230 triệu; R01/R04 không xung đột | Tập khóa, tiền theo khóa, nhóm công ty |
| T03 | Áp U1/I1/D1 tới T1 | Bảy khóa, 230 triệu nhưng đúng R02/R07/R08 | Chênh tập khóa và amount R02 |
| T04 | Áp M1 trong contract có xuất CustomerName | R01 có An Phú Mới; tiền không đổi | Giá trị field và mốc thay đổi |
| T05 | Đích vẫn T0 nhưng job báo thành công | Không nghiệm thu cập nhật | So R07/R08/R02, không chỉ net |
| T06 | Thực hiện cơ chế chạy lại được hỗ trợ trên dữ liệu T1 | Không nhân bản hoặc cộng lại thay đổi đã áp dụng | Khóa duy nhất và trạng thái cuối |
| T07 | Dùng khóa thiếu CompanyCode | Phát hiện xung đột R01/R04 và dừng | Báo cáo khóa trùng; không chọn tùy ý một dòng |
| T08 | Join text T0 làm R01 xuất hiện hai lần | Tám dòng, 330 triệu; FAIL | Khóa trùng, language/join và delta +100 |
| T09 | Bỏ R05/R06 ở T0 | Năm dòng dù net 230; FAIL | Hai khóa thiếu, tổng dương/âm sai |
| T10 | Chọn B nhưng yêu cầu Initial and Delta không đổi | Không nhận B là nguồn đạt yêu cầu | Load modes của consumer, quyết định thay đổi thiết kế nếu có |
| T11 | Chọn D cần input parameter cho replication flow đang xét | Chặn tuyến này; đánh giá phương án khác riêng | Giới hạn sản phẩm và contract tham số |
| T12 | Metadata nguồn có nhưng consumer không thấy đối tượng | BLOCKED tại discovery, không tạo luồng giả | Connection/container, điều kiện phiên bản và quyền |
| T13 | Field SignedAmount có nhưng Currency hoặc thành phần khóa bị thiếu | Chặn mapping | Diff schema, quy tắc bắt buộc |
| T14 | U1000 đọc T1 ở tầng báo cáo | Sáu khóa trong 1000, 150 triệu; không R04 | Danh tính, scope, bảng và export |
| T15 | Nguồn thay schema sau khi đã duyệt hồ sơ | Đánh giá lại tác động trước công bố | Phiên schema, field thay đổi, phép thử hồi quy |
| T16 | Không có giao dịch mới nhưng chưa xác nhận mốc tiêu thụ | Không dùng im lặng để chứng minh delta khỏe | Mốc dữ liệu/monitor và phép thử được phép |

Đạt một ca từ chối nghĩa là hệ thống hoặc quy trình đã chặn đúng điều kiện không hợp lệ. Nó không biến nguồn bị chặn thành nguồn đạt yêu cầu nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc nguyên nhân bị bỏ qua | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Chọn CDS vì preview có số | Chưa chứng minh tuyến extraction | Giữ riêng bằng chứng đọc/metadata/discovery, qua G1–G4 |
| Thấy chữ Released rồi duyệt mọi consumer | Trạng thái phát hành không tự thay hợp đồng giao diện | Ghi đúng release contract và tuyến dự kiến |
| Coi cờ extraction là cờ delta | Thiết kế lịch thay đổi trên nguồn chỉ initial | Ghi rõ mode nguồn và mode consumer cùng hỗ trợ |
| Coi mọi timestamp là cơ chế delta hoàn chỉnh | Mất thay đổi ở join, xóa hoặc biên thời gian | Chọn cơ chế được hỗ trợ và thử từng loại thay đổi |
| Coi không có CDC là không có delta ở mọi nơi | Loại nhầm các tuyến có cơ chế khác | Kết luận trong phạm vi runtime/consumer đã kiểm |
| Bật automatic CDC cho view phức tạp theo phỏng đoán | Mapping không bảo toàn đầu ra | Để nhóm kỹ thuật đánh giá cấu trúc và mapping theo release, thử field liên quan |
| Chỉ so count và net | T0 và T1 trong fixture đều bảy dòng/230 triệu | So tập khóa, tiền theo khóa, text và tổng dương/âm |
| Cộng after-image như giao dịch tăng tiền | R02 bị giữ cả 60 và 75 | Dùng khóa và semantics thay đổi của runtime, kiểm trạng thái cuối |
| Xem dòng âm là delete | Xóa nhầm credit note R08 | Tách sự kiện xóa khỏi dấu tiền nghiệp vụ |
| Thêm số thứ tự làm khóa vì source key bị thiếu | Khóa không bền qua lần đọc và cập nhật | Giải quyết hạt/khóa nguồn, không che bằng surrogate tạm |
| Dùng tài khoản admin để ép khớp rồi quên phạm vi | Kết quả không đại diện quyền dự kiến, có nguy cơ lộ dữ liệu | Thử đúng danh tính và thiết kế quyền đích riêng |
| Sao chép chứng cứ release cũ sang hệ thống mới | Bỏ qua đổi schema, deprecation hoặc điều kiện kết nối | Phiên bản hóa hồ sơ, đánh giá lại thay đổi và chạy phép thử hồi quy |

## Bài thực hành

Các bài chỉ yêu cầu phân tích fixture và thiết kế bằng chứng. Không yêu cầu tạo/sửa/xóa dữ liệu trên một hệ thống SAP thật.

### Bài 1 — Chọn nguồn và nêu điều kiện

Với bốn ứng viên A–D ở mục 5.1, yêu cầu Initial and Delta vẫn giữ nguyên. Chọn ứng viên được đưa vào phép thử, giải thích vì sao ba ứng viên còn lại không được chốt cho tuyến đang xét. B có thể được sử dụng khi nào mà không đánh tráo yêu cầu?

### Bài 2 — Hai tổng bằng nhau

Đích X tại T1 có R01–R07 nguyên trạng T0. Đích Y có R01/R02/R03/R04/R05/R06/R08, tiền R02 là 75 triệu và tên R01 là An Phú Mới. Cả hai đều bảy dòng và 230 triệu VND.

1. Đích nào khớp trạng thái mong đợi?
2. Nêu bốn quan sát theo dòng phân biệt X với Y.
3. Tính tổng dương và tổng âm của mỗi đích.

### Bài 3 — Thay đổi không phải chỉ để cộng

Một bản hiện thực sai bắt đầu từ T0 230 triệu, cộng thêm after-image R02 là 75 triệu, cộng dòng R08 là -5 triệu, bỏ qua delete R07 và không bỏ bản R02 cũ. Tính tổng sai. Nếu chỉ sửa delete R07 nhưng chưa sửa R02 thì tổng còn bao nhiêu? Viết trạng thái cuối đúng cần đạt thay cho cách cộng này.

### Bài 4 — Join và khóa

Xét độc lập ba ca tại T0:

- A: bỏ R05 và R06.
- B: join text tạo bản sao thứ hai của riêng R01.
- C: dùng khóa Document + Item, không có CompanyCode và những thành phần ngữ cảnh khác.

Tính count/net của A và B. Với C, giải thích vì sao không có một net sai duy nhất có thể dự đoán nếu chưa biết cách hệ thống xử lý xung đột. Nêu tối thiểu hai kiểm soát cần chặn trước công bố.

### Bài 5 — Quyền và thay đổi tuyến

U1000 được phép xem riêng công ty 1000. Một người đề nghị dùng tài khoản này để nghiệm thu toàn bộ source hai công ty vì “150 triệu cũng là số đúng”, rồi đổi sang ABAP SQL service vì CDS không xuất hiện qua kết nối hiện tại.

1. Kết quả T1 đúng quyền U1000 gồm những khóa nào và net bao nhiêu?
2. Vì sao kết quả đó chưa nghiệm thu toàn phạm vi tích hợp?
3. Viết một kết luận BLOCKED không đổ lỗi chắc chắn cho CDS.
4. Nêu những phần hồ sơ phải đánh giá lại khi đổi tuyến đọc.

## Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án và cách kiểm</summary>

**Bài 1.** C đủ điều kiện cho phép thử, chưa tự động đạt production. A thiếu bằng chứng extraction/discovery; B không đạt mode delta đang yêu cầu; D vướng input parameter trên tuyến replication flow đã chọn. Có thể đánh giá B cho thiết kế snapshot nếu nghiệp vụ phê duyệt lại độ mới, cửa sổ tải, tính nhất quán và xử lý thất bại; không ghi B đạt nguyên yêu cầu delta.

**Bài 2.** Y khớp. X còn R07, thiếu R08, R02 còn 60 và text R01 còn An Phú. X có tổng dương 280/âm -50; Y có dương 285/âm -55 triệu VND. Hai net cùng 230 nhưng trạng thái khác. Cần so thêm khóa đầy đủ, currency và snapshot khi kiểm dữ liệu thật.

**Bài 3.** Tổng sai là `230 + 75 - 5 = 300` triệu VND. Nếu chỉ loại R07 thì còn 290, vẫn cao hơn đúng 60 vì giữ bản R02 cũ. Đúng phải thay 60 bằng 75, thêm R08 -5, loại R07 10: `230 - 60 + 75 - 5 - 10 = 230`. R02 chỉ có một khóa với 75; R07 vắng; R08 tồn tại; R01 text mới.

**Bài 4.** A: năm dòng, net 230; dương 250, âm -20. B: tám dòng, net 330; dương 380, âm -50. C tạo xung đột R01/R04 cùng 900001/001; engine có thể báo lỗi, ghi đè theo thứ tự hay tạo xử lý khác, nên không tự bịa một số sai tất yếu. Chặn khóa thiếu/trùng; kiểm chênh tập khóa và tiền từng khóa; kiểm join cardinality/ngôn ngữ; không giải quyết bằng DISTINCT khi chưa rõ hạt.

**Bài 5.** U1000 tại T1 thấy R01/R02/R03/R05/R06/R08, sáu dòng, 150 triệu VND, không R04. Kết quả đúng phạm vi hẹp không chứng minh danh tính tích hợp đọc được R04 theo phê duyệt. Kết luận mẫu: “Chưa phát hiện đối tượng qua connection và danh tính dự kiến; chặn G4 để kiểm prerequisite, release, container và quyền. Chưa kết luận CDS không có khả năng extraction.” Đổi tuyến phải đánh giá lại exposure/hợp đồng, tương thích nguồn–consumer, schema/khóa, load mode, semantics delta/delete, danh tính/quyền, độ mới và chứng cứ thử nghiệm. Không kế thừa nhãn PASS cũ một cách tự động.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một CDS có data preview đúng vẫn chưa đủ để thiết kế pipeline?
2. `I_DataExtractionEnabledView` giúp trả lời gì và không thay thế phép kiểm nào?
3. Có thể coi cờ CDC là cam kết delta cho mọi consumer không?
4. Vì sao nguồn có tham số bắt buộc cần được xét sớm trên tuyến replication flow?
5. Tại sao T1 có cùng count/net T0 lại là phép thử hữu ích?
6. Xóa bản ghi thử nghiệm khác gì thêm một credit note âm, và phải giữ giới hạn an toàn nào?

<details>
<summary>Mở gợi ý trả lời</summary>

1. Preview chứng minh một đường đọc dưới một danh tính; chưa chứng minh extraction, release contract, discovery, mode và hành vi cập nhật của tuyến cần dùng.
2. Danh mục hỗ trợ tra cứu khả năng extraction/release/CDC được công bố. Nó không thay thế xác minh hợp đồng cụ thể, consumer, quyền, schema và đối chiếu dữ liệu.
3. Không. Nguồn, runtime và consumer phải cùng hỗ trợ cách tiêu thụ đó; vẫn phải thử trạng thái đích.
4. Người preview có thể nhập giá trị nhưng replication flow có giới hạn input parameter; phát hiện muộn có thể buộc đổi tuyến hoặc nguồn.
5. Nó ngăn nghiệm thu giả bằng count/net: một đích hoàn toàn không cập nhật vẫn đạt hai số ấy. R02/R07/R08 và text R01 phơi bày sự khác biệt.
6. Delete làm khóa không còn trong trạng thái hiện tại; credit note là dòng nghiệp vụ có khóa và số âm. Chỉ xóa dòng mô phỏng TEST_ONLY được phép, không xóa chứng từ thật để chạy bài thử.

</details>

## Checklist nghiệm thu lựa chọn CDS

- [ ] Ghi đúng hệ thống/client, edition, release và mốc kiểm tra.
- [ ] Tên entity không bị nhầm với label hay SQL view name.
- [ ] Tài liệu và trạng thái release phù hợp cách sử dụng dự kiến.
- [ ] Khả năng extraction được kiểm chứng, không chỉ data preview.
- [ ] Cơ chế delta và mode consumer được ghi riêng, không suy từ tên CDC.
- [ ] Connection, container, source object và schema đã được đối chiếu hai phía.
- [ ] Tham số bắt buộc, filter và giới hạn tuyến được đánh giá trước thiết kế.
- [ ] Hạt, khóa đầy đủ, dấu, đơn vị tiền và ngữ nghĩa ngày đã chốt.
- [ ] Initial được so bằng tập khóa và giá trị từng dòng, không chỉ count/net.
- [ ] Các thay đổi tác động đầu ra, kể cả text liên quan, có phép thử đúng phạm vi.
- [ ] Phân biệt thay giá trị cùng khóa, thêm dòng âm và delete được phép.
- [ ] Chạy lại không nhân dòng; không tự reset queue/subscriber để ép khớp.
- [ ] Đúng danh tính và quyền của cả luồng tích hợp lẫn người đọc bản sao.
- [ ] Kết luận ghi rõ bằng chứng thật, quan sát giả lập và phần còn BLOCKED.
- [ ] Đổi release, schema hoặc tuyến đọc có điều kiện đánh giá lại.

## Tài liệu tham khảo

Các nguồn SAP dưới đây dùng cho khả năng sản phẩm và giới hạn kỹ thuật; fixture, số tiền, nhãn cổng và dossier là thiết kế riêng của bài. Chọn đúng phiên bản tương ứng hệ thống, không xem tài liệu NetWeaver/ABAP cũ như cam kết hỗ trợ của mọi consumer hiện tại.

1. [SAP Help — CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html): mục đích và thuộc tính của I_DataExtractionEnabledView.
2. [SAP Help — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): tìm CDS, trạng thái và bộ lọc extraction trong phạm vi ứng dụng được mô tả.
3. [SAP Help — Analytics Annotations, ABAP Platform 2021](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/c2dd92fb83784c4a87e16e66abeeacbd.html?version=202110.002): extraction và khai báo CDC tự động/mapping.
4. [SAP Help — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html): prerequisite theo nguồn và release/security notes. [Bản nguồn tài liệu chính thức SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md).
5. [SAP Help — SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a49a1e3cc50f4af89711d8306bdd8f26.html): phân biệt các khả năng của kết nối và nguồn CDS của replication flow.
6. [SAP Help — Creating a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/25e2bd7a70d44ac5b05e844f9e913471.html): các loại nguồn, chế độ và giới hạn input parameter. [Bản nguồn chính thức SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md).
7. [SAP Help — Information About Data Transfer via ODP from ABAP CDS Views](https://help.sap.com/docs/SAP_NETWEAVER_750/ccc9cdbdc6cd4eceaf1e5485b1bf8f4b/af11a5cb6d2e4d4f90d344f58fa0fb1d.html): cơ chế và giới hạn của tuyến ODP được mô tả, không suy chung cho replication flow.
8. [SAP Help — Data Extraction, Custom CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2f8f8f549ab4472b97b7f90a0ee28291.html): scenario key-user và quy tắc riêng cho nguồn tự tạo.
9. [SAP Help — ABAP CDS Access Control, classic 2025](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-access-control?version=classic_2025): phạm vi kiểm quyền và giới hạn khi bọc entity.
