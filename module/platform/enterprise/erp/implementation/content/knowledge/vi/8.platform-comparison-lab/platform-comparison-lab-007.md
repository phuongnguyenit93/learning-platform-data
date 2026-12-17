# Kiểm chứng fit-gap theo ngành bằng biến thể lô, serial, chất lượng hoặc dịch vụ trên kịch bản mẫu

## 1. Mục tiêu của lab và bối cảnh triển khai ERP

Một giải pháp ERP có thể đáp ứng quy trình mua–bán–kho cơ bản nhưng vẫn không phù hợp với đặc thù ngành. Ví dụ: nhà phân phối thực phẩm cần truy xuất theo **lô và hạn sử dụng**; doanh nghiệp thiết bị cần theo dõi **serial từng đơn vị**; nhà sản xuất cần **kiểm soát chất lượng, cách ly và phê duyệt xuất kho**; công ty bảo trì cần quản lý **phiếu dịch vụ, thời gian đáp ứng, vật tư và chi phí công việc**. Nếu chỉ xem demo một giao dịch nhập kho và xuất hóa đơn thành công, các khoảng trống quan trọng thường không lộ ra.

Bài thuộc chương **Lab và đối chứng** của dịch vụ **ERP_IMPLEMENTATION**. Phạm vi dịch vụ là lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, kết quả lab phải phục vụ cả **quyết định chọn nền tảng** lẫn **kế hoạch cấu hình, tích hợp, di chuyển dữ liệu, SIT/UAT và go-live**.

Sau bài này, người học có thể:

- Xác định biến thể nghiệp vụ theo ngành và chuyển chúng thành yêu cầu có tiêu chí nghiệm thu rõ.
- Chuẩn bị cùng một bộ kịch bản, dữ liệu kiểm thử, vai trò và bằng chứng cho các ERP ứng viên.
- Phân biệt **fit chuẩn**, **fit qua cấu hình**, **fit nhờ mở rộng/tích hợp**, **workaround** và **gap chưa được chứng minh**.
- Thực thi bốn nhánh lab minh họa: **lot**, **serial**, **quality** và **service**; kiểm tra cả kết quả đúng và các tình huống phải bị hệ thống từ chối.
- Chấm điểm có trọng số mà không che khuất điều kiện loại trừ bắt buộc, lưu lại rủi ro và công sức triển khai.
- Viết kết luận đối chứng có thể truy vết tới test case, ảnh chụp/log, mapping dữ liệu, chủ xử lý và quyết định.

**Phạm vi và giả định:** toàn bộ mã hàng, lô, serial, thời gian, tiền và số liệu dưới đây là **dữ liệu học tập giả định**. Chúng không khẳng định tính năng hay năng lực của một thương hiệu ERP nào; cũng không phải mức yêu cầu chuẩn cho mọi ngành. Chính sách hạn dùng, lấy mẫu chất lượng, bảo hành, kế toán và quy định pháp lý phải được doanh nghiệp/phụ trách chuyên môn xác nhận.

## 2. Fit-gap theo ngành khác gì checklist tính năng?

**Fit-gap** đối chiếu yêu cầu vận hành đích của doanh nghiệp với năng lực được chứng minh của giải pháp. Nó không đồng nghĩa chỉ tick “Có/Không” trong tài liệu marketing.

Một yêu cầu có thể được phân loại như sau:

| Phân loại | Đặc điểm | Hệ quả cho triển khai |
|---|---|---|
| **Fit – standard** | Sản phẩm trong phiên bản được đề xuất hỗ trợ trực tiếp; demo theo quy trình và dữ liệu tương ứng đã đạt | Cần xác nhận quyền, cấu hình chuẩn, báo cáo và phạm vi license. |
| **Fit – configuration** | Đáp ứng qua tham số, workflow, nhóm quyền, cấu hình biểu mẫu/báo cáo được nhà cung cấp hỗ trợ | Cần estimate cấu hình, bộ test regression và chủ sở hữu. |
| **Fit – extension** | Cần mở rộng bằng API, module bổ sung hoặc cơ chế phát triển chính thức | Cần bản thiết kế, PoC, dự toán, kiểm thử, cam kết tương thích khi nâng cấp. |
| **Partial fit** | Đạt luồng chính nhưng thiếu ngoại lệ, kiểm soát hoặc khả năng truy vết quan trọng | Phải mô tả mức độ ảnh hưởng, phương án xử lý và residual risk. |
| **Workaround** | Chuyển một phần xử lý sang Excel/email/quy trình thủ công | Phải đo chi phí vận hành, lỗi đối soát, quyền kiểm soát và khả năng mở rộng. |
| **Gap / no fit** | Không đạt yêu cầu hoặc không có phương án khả thi trong giới hạn dự án | Có thể loại nếu là gate; nếu không phải gate, ghi quyết định và tác động. |
| **Pending evidence** | Nhà cung cấp tuyên bố hỗ trợ nhưng chưa trình diễn/kiểm chứng đủ | Không được tự coi là Pass; lên lịch xác minh hoặc ghi điều kiện quyết định. |

**Phân biệt hai đánh giá:** “có trường serial” chỉ là tính năng; “không thể bàn giao cùng serial cho hai khách hàng, kể cả khi hai nhân viên làm đồng thời” mới là hành vi nghiệp vụ cần kiểm chứng. “Có quản lý chất lượng” không tự chứng minh một lô bị giữ sẽ bị chặn xuất ở mọi kênh, kể cả API từ hệ thống bán hàng.

### 2.1. Từ đặc thù ngành tới bài kiểm tra

| Biến thể | Nhu cầu nghiệp vụ | Câu hỏi thực nghiệm cần trả lời |
|---|---|---|
| **Theo lô (lot/batch)** | Truy xuất nguồn gốc, hạn dùng, FEFO, thu hồi có phạm vi chính xác | Đơn hàng nào nhận lô bị thu hồi, hiện còn bao nhiêu hàng cùng lô ở từng vị trí, người dùng có bán hàng bị chặn không? |
| **Theo serial** | Mỗi đơn vị có định danh riêng, lịch sử bàn giao, bảo hành, sửa chữa | Một số serial có thể đồng thời gắn cho hai hàng xuất không; trả về rồi đưa lại kho có đúng trạng thái không? |
| **Chất lượng (QA/QC)** | Kết quả kiểm định quyết định khả năng sử dụng/xuất hàng; nonconformance, rework, release | Lô chưa được duyệt có bị chặn dùng và giao không; ai được phép giải phóng; dấu vết phê duyệt ở đâu? |
| **Dịch vụ (service)** | Service order, SLA, công lao động, vật tư, bảo hành, chi phí và hóa đơn | Có thể truy từ yêu cầu khách hàng tới lịch kỹ thuật viên, vật tư xuất, thời gian, chi phí, hóa đơn và điều khoản hợp đồng không? |

Không phải doanh nghiệp nào cũng cần bốn biến thể. Một nhà sản xuất có thể cần cả lot, serial và QC; một công ty bảo trì có thể cần serial và service. **Trong lab, mỗi nhánh dùng bộ dữ liệu riêng** để dễ đối chứng; chỉ kết hợp liên nhánh trong PoC end-to-end sau khi yêu cầu thực tế chứng minh cần thiết.

## 3. Thiết kế môi trường đối chứng công bằng

### 3.1. Nguyên tắc so sánh các nền tảng

Tổ chức cùng một điều kiện đánh giá cho ERP ứng viên A, B hoặc các ứng viên khác:

1. **Đóng băng yêu cầu và kịch bản:** ID, phiên bản, điều kiện tiền đề, hành động, kết quả kỳ vọng, loại bằng chứng và tiêu chí loại trừ.
2. **Dùng phiên bản sản phẩm thực được chào bán:** ghi deployment model, phiên bản, license, add-on, cấu hình, vùng triển khai và bên chịu trách nhiệm.
3. **Cho cùng quyền chuẩn bị:** cùng thời lượng, bộ dữ liệu và câu hỏi; mọi điều chỉnh kịch bản phải được công bố đồng đều.
4. **Dùng vai trò nghiệp vụ thực:** người mua, kho, QC, dịch vụ, kế toán, quản trị hệ thống; không để tài khoản admin thao tác thay cho mọi vai trò.
5. **Thử cả đường đúng và đường sai:** thao tác phải bị chặn là bằng chứng kiểm soát quan trọng không kém thao tác thành công.
6. **Đối soát chéo:** số liệu nghiệp vụ, lịch sử đối tượng, tồn kho/giá trị, bút toán nếu thuộc phạm vi, log tích hợp và báo cáo phải nhất quán.
7. **Ghi nguồn minh chứng:** screenshot gắn testcase, bản export, event log, report ID, trạng thái cấu hình, người xác nhận và ngày thử.
8. **Reset giữa các lần chạy:** dữ liệu mỗi ứng viên và mỗi nhánh phải khởi đầu từ cùng baseline, tránh làm thay đổi tồn kho/serial từ testcase trước.

**Không coi chức năng custom vừa dựng riêng cho buổi demo là “standard fit”** nếu sản phẩm chỉ đạt nhờ phát triển chưa được đưa vào phạm vi cung cấp hoặc không được hỗ trợ chính thức. Ghi rõ cách đạt, estimate và cam kết kiểm thử/nâng cấp.

### 3.2. Vai trò và trách nhiệm trong lab

| Vai trò | Việc phải làm |
|---|---|
| **Process owner** | Quyết định ý nghĩa nghiệp vụ, ngoại lệ, mức độ bắt buộc và tiêu chí chấp nhận. |
| **Business analyst (BA)** | Chuẩn hóa script, ghi nhận bước demo, fit–gap, giả định và open items. |
| **Key user kho / sản xuất / QA / dịch vụ** | Thực hiện hoặc quan sát thao tác dưới đúng quyền và xác nhận kết quả tác nghiệp. |
| **Kiến trúc sư ERP/tích hợp** | Xác minh kiến trúc, API, event, hạn chế kỹ thuật, khả năng nâng cấp và phương án mở rộng. |
| **Data lead** | Xác minh master data, lô/serial/trạng thái, định nghĩa trường, mapping nguồn–đích và chuyển đổi. |
| **Kế toán / kiểm soát nội bộ** | Xác minh ảnh hưởng tồn kho, công nợ, chi phí, doanh thu, quyền phê duyệt, chứng cứ kiểm toán. |
| **QA/test lead** | Chuẩn hóa expected results, quản lý testcase, bằng chứng, lỗi và báo cáo Pass/Fail. |
| **Đại diện nhà cung cấp/đối tác triển khai** | Giải thích tính năng, điều kiện license, cấu hình, phát triển, hạn chế và cam kết. |

### 3.3. Dữ liệu và điều kiện môi trường tối thiểu

Mỗi phép thử phải có:
- Mã hệ thống/ứng viên, phiên bản build, gói chức năng, database/test tenant và thời điểm.
- Master data: sản phẩm/dịch vụ, đơn vị tính, kho, vị trí, khách hàng, nhà cung cấp, nhân viên, bảng giá, quyền.
- Dữ liệu đầu kỳ và các giao dịch tiền đề; **snapshot/reset** hoặc thủ tục tái tạo.
- Kết quả kỳ vọng với số lượng, trạng thái, người có quyền, số liệu và cảnh báo.
- Phương pháp quan sát: màn hình, report, API response, audit log, số dư theo trạng thái.
- Quy trình lấy chứng cứ, ẩn danh dữ liệu và đánh dấu điều chưa kiểm chứng.

Dữ liệu ví dụ của các nhánh A–D sau đây **độc lập**. Mã sản phẩm, kho và số lượng giữa các nhánh không được gộp hoặc dùng làm số liệu tồn cuối cùng chung.

## 4. Bộ kịch bản lõi và tổ chức kiểm thử

Dù khác ngành, nhiều quy trình cùng có xương sống:

**Tạo nhu cầu/đơn → nhận hoặc đăng ký đối tượng → kiểm tra điều kiện/quyền → xác nhận tồn hoặc năng lực → xuất/dịch vụ → chứng từ tài chính → đối soát và báo cáo → xử lý ngoại lệ.**

Một cách gắn mã test case:

| ID | Thử nghiệm | Kết quả chung cần có |
|---|---|---|
| CORE-01 | Tạo master data với thuộc tính ngành bắt buộc | Mã duy nhất, định dạng hợp lệ, thuộc tính/đơn vị tính và hiệu lực đúng. |
| CORE-02 | Tạo chứng từ nguồn và ghi nhận bước thực hiện | Chứng từ có ID, trạng thái, người thao tác, liên kết trước/sau. |
| CORE-03 | Thử quyền không hợp lệ | Giao dịch/chuyển trạng thái bị từ chối, có dấu vết phù hợp. |
| CORE-04 | Phát lại event/tích hợp khi timeout | Không tạo giao dịch trùng hoặc mất dữ liệu theo tiêu chí được duyệt. |
| CORE-05 | Chạy báo cáo/đối soát sau giao dịch | Số lượng, giá trị, trạng thái và đối tượng khớp kỳ và điều kiện lọc. |
| CORE-06 | Sửa/hủy/hoàn hoặc xử lý ngoại lệ | Trạng thái và dữ liệu được điều chỉnh có kiểm soát, không xóa lịch sử tùy tiện. |

Với từng ngành, phải bổ sung nhánh đặc thù dưới đây; không chấp nhận kết luận “đạt” chỉ từ bộ CORE.

### 4.1. Phân loại kết quả test

- **Pass:** kết quả thực tế khớp tiêu chí đã chốt; bằng chứng có thể lặp lại được.
- **Fail:** kết quả kiểm thử trái tiêu chí; nêu thao tác, expected/actual, môi trường và lỗi.
- **Blocked:** điều kiện tiền đề, quyền hoặc hệ thống phụ không sẵn sàng nên chưa thực thi được; phân biệt với lỗi sản phẩm.
- **Not run:** chưa thực hiện; không cho điểm như Pass.
- **Conditional pass:** chỉ được dùng khi tiêu chí có quy định điều kiện chấp nhận rõ và chủ yêu cầu đã phê duyệt; không che lỗi gate bắt buộc.

Một “bài demo thành công” chưa đủ để đánh giá hiệu năng hoặc tính khả dụng ở tải sản xuất. Thử tải, thử phục hồi và an toàn thông tin phải có kế hoạch riêng với dữ liệu và môi trường đại diện.

## 5. Nhánh A — Truy xuất lô, hạn dùng và thu hồi

### 5.1. Bối cảnh giả định

Doanh nghiệp phân phối hàng có hạn sử dụng, yêu cầu ghi nhận lô ở mỗi lần nhập/xuất, ưu tiên **FEFO (first-expired, first-out: xuất lô có hạn dùng gần nhất trước)** khi các lô đều đủ điều kiện và có khả năng truy ngược lô tới nhà cung cấp, khách hàng. Trạng thái lot *Blocked/Quarantine* phải ngăn tạo giao dịch xuất thực tế.

**Bộ dữ liệu riêng của nhánh A:**

| Thuộc tính | Giá trị |
|---|---|
| SKU | LOT-FOOD-01, đơn vị chiếc |
| Kho | WH-A; một vị trí có thể bán và một vị trí cách ly |
| Lô L-A01 | Nhập **60 chiếc**, ngày hết hạn **31/05/2027**, nhà cung cấp SUP-A |
| Lô L-A02 | Nhập **40 chiếc**, ngày hết hạn **31/10/2027**, nhà cung cấp SUP-A |
| Tổng nhập | **100 chiếc**, tất cả đạt điều kiện bán tại lúc bắt đầu |
| Đơn khách hàng | SO-A01: giao **50 chiếc** trước khi lô hết hạn, không có hạn chế khác |
| Quy tắc | FEFO bắt buộc khi các lô đều hợp lệ; có thể chọn thủ công chỉ khi chính sách cho phép và có log |
| Bất thường | Sau khi giao SO-A01, phát lệnh thu hồi riêng **lô L-A01** |

Ngày giao hàng trong ca này giả định **trước 31/05/2027** để hai lô cùng còn hạn. Không dùng giả định FEFO để kết luận sản phẩm tuân thủ pháp luật nếu thiếu chính sách về thời hạn sử dụng tối thiểu khi giao.

### 5.2. Script thực hiện

1. Tạo mặt hàng theo lô, cấu hình trường lot ID, ngày sản xuất/hạn dùng nếu yêu cầu, quy tắc trạng thái và FEFO.
2. Tạo chứng từ nhận **60 chiếc L-A01** và **40 chiếc L-A02**; kiểm tra tổng nhập **100** và báo cáo tồn theo lô.
3. Tạo SO-A01 số lượng 50; chạy đề xuất pick theo FEFO. Kỳ vọng lấy **50 từ L-A01** vì có hạn sớm hơn.
4. Xác nhận xuất và hóa đơn/chứng từ liên quan nếu nằm trong phạm vi; truy ngược SO-A01 → phiếu xuất → lô → phiếu nhập/nhà cung cấp.
5. Bật trạng thái thu hồi/cách ly **L-A01**. Kỳ vọng tồn lô này còn **10** và tất cả **10** phải không còn xuất được; lô L-A02 vẫn có **40** khả dụng.
6. Thử tạo giao hàng cho **1 chiếc L-A01** bằng vai trò nhân viên bán/kho và bằng API nếu có kết nối. Hệ thống phải **chặn** theo chính sách, không chỉ hiện cảnh báo có thể bỏ qua.
7. Xuất danh sách **50 chiếc L-A01 đã giao** và khách hàng/chứng từ liên quan để phục vụ truy xuất thu hồi; kiểm tra không kéo nhầm 40 chiếc L-A02.
8. Thực hiện truy vấn báo cáo tồn theo trạng thái, lot, hạn sử dụng, vị trí, khách hàng và ngày giao.

### 5.3. Expected results cần đối soát

| Chỉ số sau giao và cách ly | Kỳ vọng |
|---|---:|
| Tổng nhập | 100 |
| Tổng đã giao | 50 |
| Tồn vật lý chưa xuất | 50 |
| L-A01 còn vật lý | 10 |
| L-A01 bị cách ly/không khả dụng | 10 |
| L-A02 còn vật lý và khả dụng | 40 |
| Tổng **khả dụng** sau thu hồi | **40** |
| Số lượng L-A01 phải truy xuất đã giao | **50** |

**Kiểm tra:** tồn vật lý 10+40=50; trong đó 10 cách ly, 40 khả dụng. **Tồn vật lý không đồng nghĩa tồn khả dụng**. Nếu hệ thống hiển thị 50 available sau khi block lô, test FAIL dù tổng tồn kho vẫn bằng 50.

### 5.4. Các biến thể khó cần thử thêm

- Giao hàng cận hạn: hệ thống có kiểm tra hạn dùng tối thiểu theo khách hàng/kênh giao hay không?
- Hai lô cùng hạn: cách xác định ưu tiên phụ theo FIFO hay chính sách nào?
- Hàng trả lại từ khách: lô và lịch sử truy xuất có giữ được, trạng thái có vào vùng chờ kiểm tra không?
- Chuyển kho hoặc đóng gói lại: quan hệ **lot gốc – lot mới** có truy vết và không làm mất lịch sử không?
- Một lô của nhà cung cấp giao nhiều lần: định danh duy nhất phải xét nhà cung cấp, SKU và phạm vi hệ thống.
- Hạn dùng hoặc trạng thái bị sửa sau khi đã giao: có log ai thay đổi, trước/sau và phê duyệt không?
- API/POS/WMS: nếu giao dịch từ bên ngoài bỏ qua màn hình ERP, bộ quy tắc block lô còn được cưỡng chế không?

**Điểm fit-gap trọng yếu:** nếu ERP chỉ lưu lot như một trường văn bản nhưng không phân biệt tồn khả dụng, không thể block giao hàng và không truy xuất được đơn khách hàng, đó là khoảng trống nghiêm trọng cho nhu cầu thu hồi.

## 6. Nhánh B — Serial từng đơn vị, vòng đời và đổi trả

### 6.1. Bối cảnh và dữ liệu

Đây là **một ca độc lập** với nhánh lô. Doanh nghiệp phân phối thiết bị cần mỗi thiết bị có serial riêng, mỗi serial chỉ ở **một trạng thái vị trí/quyền sở hữu hợp lệ tại cùng một thời điểm**, đồng thời quản lý lịch sử giao hàng, bảo hành và nhận trả.

| Thuộc tính | Giá trị |
|---|---|
| SKU | DEV-SER-01 |
| Phiếu nhập | GR-B01, **4 thiết bị** |
| Serial | SER-001, SER-002, SER-003, SER-004; không trùng nhau |
| Kho đầu kỳ | WH-B, 4 thiết bị sẵn sàng bán |
| Đơn hàng | SO-B01, giao **SER-001** và **SER-002** cho khách C-B01 |
| Sự kiện trả | Khách trả **SER-002** theo phiếu RMA-B01, trạng thái **chờ kiểm tra/cách ly** |
| Quy tắc | Serial ở một đơn giao đang hiệu lực không thể được giao tiếp lần hai; hàng trả chưa có quyết định QC không tự đưa về available |

### 6.2. Script kiểm chứng

1. Cấu hình sản phẩm quản lý theo serial tại nhận/giao; thử nhập serial trùng **SER-001 hai lần** vào cùng phạm vi cần duy nhất. Kỳ vọng hệ thống chặn theo quy tắc duy nhất được duyệt.
2. Nhập bốn serial, kiểm tra không có record thiếu hoặc trùng, số lượng theo kho = **4**.
3. Giao SO-B01 hai thiết bị, xác nhận **SER-001** và **SER-002** gắn đúng khách C-B01; còn **SER-003, SER-004** khả dụng.
4. Thử giao lại **SER-001** cho SO-B02 khi chưa có giao dịch trả nhận hợp lệ; phải bị từ chối.
5. Đăng ký RMA-B01 cho SER-002 từ khách C-B01; nhận hàng trả vào vị trí **quarantine** và liên kết ngược tới invoice/delivery gốc.
6. Thử bán ngay SER-002 trước khi có kiểm định/giải phóng: phải bị chặn.
7. Tra lịch sử SER-002: nhập kho → giao khách → nhận RMA → chờ kiểm tra; xác nhận người thao tác, mốc thời gian và căn cứ nghiệp vụ.
8. Nếu phạm vi có bảo hành/repair, mở phiếu sửa chữa gắn cùng serial và hợp đồng; **không tự giả định** mọi RMA đều được bảo hành miễn phí.

### 6.3. Tồn và trạng thái kỳ vọng

| Nhóm trạng thái sau RMA | Serial | Số lượng |
|---|---|---:|
| Chưa bán, khả dụng | SER-003, SER-004 | **2** |
| Đã giao và còn ở khách | SER-001 | **1** |
| Đã trả về, chờ kiểm tra | SER-002 | **1** |
| **Tổng thiết bị theo vòng đời của ca** | 4 serial duy nhất | **4** |

**Kho vật lý** hiện có **3** thiết bị (SER-002, 003, 004), nhưng **tồn khả dụng để bán chỉ là 2** (SER-003, 004). Đừng lấy số lượng thiết bị “đã từng nhập” làm tồn. Việc ghi giảm doanh thu/công nợ và nhập lại giá trị hàng trả phụ thuộc trạng thái RMA và chính sách kế toán; lab này kiểm tra trước hết **vòng đời serial và tính toàn vẹn số lượng**.

### 6.4. Negative/edge tests

| Thử nghiệm | Tiêu chí chấp nhận |
|---|---|
| Trùng serial khi nhập | Không tạo 2 đơn vị cùng serial trong phạm vi uniqueness đã duyệt. |
| Hai nhân viên giao cùng serial gần đồng thời | Chỉ một giao dịch có thể hoàn tất; giao dịch còn lại thất bại rõ ràng, không sinh tồn âm/đặt trùng. |
| Giao serial thuộc kho khác hoặc thuộc khách khác | Chặn hoặc yêu cầu quy trình chuyển hợp lệ theo quyền. |
| Gán bảo hành sau đổi máy | Hợp đồng bảo hành gắn đúng serial gốc/serial thay thế theo lịch sử, không mất dấu vết. |
| Hoàn trả thiết bị sau hết hạn bảo hành | Phân biệt điều kiện dịch vụ/thu phí, không tự động coi hợp lệ hoặc miễn phí. |
| Xóa/sửa serial đã giao | Không làm đứt liên kết chứng từ; sửa sai có quyền, lý do, log và quy trình. |
| Xuất dữ liệu khi chuyển ERP | Serial, tình trạng, khách đang giữ, lịch sử bắt buộc và warranty phải mapping theo phạm vi chuyển đổi. |

**Gap thường gặp:** chỉ theo dõi serial tại màn hình giao nhận nhưng không liên kết bảo hành/RMA, không kiểm soát giao trùng hoặc thiếu API kiểm tra serial; đây là gap quy trình E2E, dù giao diện “có cột serial”.

## 7. Nhánh C — Kiểm định chất lượng, hold/release và nonconformance

### 7.1. Bối cảnh và chính sách giả định

Doanh nghiệp sản xuất hoặc phân phối nguyên vật liệu có quy trình kiểm tra chất lượng đầu vào trước khi cho phép xuất dùng hoặc bán. Để minh họa đơn giản, doanh nghiệp **đã phê duyệt riêng cho ca học** quy tắc nhận mẫu: lấy **10 mẫu** từ lô 100 đơn vị; **chỉ chấp nhận lô khi số mẫu lỗi bằng 0** (*acceptance number c = 0*). Nếu có ít nhất một lỗi trong mẫu, cả lô **bị giữ để xử lý theo quy trình**; kết quả không tự suy luận tỷ lệ lỗi của toàn lô.

**Bộ dữ liệu riêng của nhánh C:**

| Thuộc tính | Giá trị |
|---|---|
| Mặt hàng | MAT-QC-01 |
| Nhập hàng | GR-C01: **100 đơn vị**, lô QC-C01 |
| Trạng thái sau nhận | Quarantine / Pending inspection |
| Sampling plan trong bài | Chọn 10 mẫu đã định danh; c=0 |
| Kết quả đo | 8 mẫu đạt, **2 mẫu không đạt** |
| Kết luận chính sách | Vì 2 > 0, lô **không đạt điều kiện release**, giữ cả 100 |
| Người có quyền release | QC manager được phê duyệt; người nhận kho không có quyền override |
| Hành động dự kiến | Lập nonconformance NCR-C01; quyết định trả nhà cung cấp, kiểm lại, tái chế hoặc chấp nhận có điều kiện chỉ theo phê duyệt phù hợp |

Sampling plan trên là **giả định minh họa**, không phải khuyến nghị kỹ thuật kiểm định hay quy tắc áp dụng chung. Kế hoạch thật tùy tiêu chuẩn chất lượng, sản phẩm, rủi ro và trách nhiệm chuyên môn.

### 7.2. Script thực thi

1. Tạo nhóm sản phẩm phải kiểm định đầu vào, quy tắc **receipt → quality hold → inspection → disposition**.
2. Nhận 100 đơn vị GR-C01; kiểm tra trạng thái toàn bộ **100 không khả dụng** trước khi có quyết định QC.
3. Tạo inspection order INSP-C01 gắn GR-C01, lot QC-C01, người kiểm, tiêu chí mẫu và cách lưu kết quả.
4. Ghi 10 kết quả với 2 Fail; hệ thống phải cho kết luận **Reject/Hold** theo rule c=0 đã chốt.
5. Tạo NCR-C01, chọn mức độ và phương án xử lý, giao người có trách nhiệm; thử cấp quyền kho tự đổi sang Released và phải bị chặn.
6. Thử tạo pick hoặc consumption trong sản xuất cho **1 đơn vị QC-C01** khi đang hold; hệ thống phải chặn tại nơi thực thi, kể cả khi gửi lệnh từ WMS/MES qua tích hợp.
7. Thử phê duyệt disposition theo đúng workflow nhưng **không yêu cầu giải phóng hàng không đạt trái chính sách**. Nếu chọn trả nhà cung cấp, mô phỏng phiếu return và cập nhật số lượng.
8. Xác minh audit trail: bản kiểm nghiệm, cấu hình rule, 2 mẫu lỗi, người duyệt quyết định, lệnh xuất bị từ chối và log giao tiếp.

### 7.3. Expected results và tác động số lượng

Ngay sau inspection không đạt, trước khi trả hàng:

| Trạng thái | Số lượng |
|---|---:|
| Nhận vật lý | 100 |
| Available for issue/sale | **0** |
| Quality hold / quarantine | **100** |
| Đã giao hoặc tiêu thụ | **0** |
| Số mẫu kiểm tra đã ghi kết quả | 10 |
| Trong đó mẫu không đạt | 2 |

**Không suy diễn 2 mẫu lỗi nghĩa là chỉ giữ 2 đơn vị.** Quy tắc c=0 của tình huống yêu cầu giữ toàn lô 100. Nếu sau đó quyết định trả toàn bộ 100 đơn vị và phiếu trả đã hoàn tất, số lượng vật lý trong kho của ca trở thành **0**; đây là **trạng thái sau một giao dịch mới**, không được dùng để “sửa” kết quả hold ban đầu.

**Hạch toán kế toán** của nhận hàng, hàng chờ kiểm, trả nhà cung cấp và chi phí không chất lượng phụ thuộc thời điểm chuyển quyền kiểm soát, chính sách kế toán và cách tổ chức ERP. Kiểm thử phải đối soát số lượng và giá trị đúng theo các quy tắc đã được phê duyệt, không tự tạo bút toán doanh thu/giá vốn chỉ vì đã lập inspection.

### 7.4. Các nhánh ngành cần xem xét

- Kiểm tra nhiều công đoạn (incoming, in-process, final) và điều kiện release ở mỗi điểm.
- Kết quả theo lô, serial, công đoạn hoặc mẫu; chứng thư chất lượng (CoA) và tệp đính kèm.
- Thử lại/retest: liệu hệ thống lưu kết quả ban đầu, lý do thử lại và người phê duyệt?
- **Rework/regrade:** chuyển đổi trạng thái, định mức hao hụt, chi phí và truy vết nguồn.
- **Concession/deviation:** chấp nhận ngoại lệ có thẩm quyền và thời hạn, không cho phép người dùng tự bỏ kiểm soát.
- **CAPA:** quản lý nguyên nhân gốc, hành động khắc phục/phòng ngừa nếu phạm vi yêu cầu.
- **Traceability:** nếu lỗi phát hiện sau giao hàng, liên kết NCR tới lot/serial và lệnh thu hồi.
- **QC khi offline/mất kết nối:** kết quả pending phải không bị mặc nhiên coi là Pass.

**Gap trọng yếu:** ERP ghi được một checklist kiểm tra nhưng không thực thi quyền hold/release khi xuất hàng và không lưu vết quyết định là thiếu cơ chế kiểm soát chất lượng đầu-cuối.

## 8. Nhánh D — Dịch vụ hiện trường, SLA, vật tư và hóa đơn

### 8.1. Bối cảnh và dữ liệu độc lập

Doanh nghiệp cung cấp dịch vụ bảo trì thiết bị tính phí theo công lao động và vật tư. Một service order phải kết nối từ yêu cầu khách hàng đến lịch xử lý, xác nhận thời gian, tiêu hao phụ tùng, quyết toán và hóa đơn.

| Thuộc tính | Giá trị |
|---|---|
| Khách hàng và hợp đồng | C-D01, hợp đồng dịch vụ tính phí, **không thuộc bảo hành** |
| Yêu cầu | SR-D01 mở **09:00 ngày làm việc**, service order SO-SVC-D01 |
| SLA phản hồi | Phải có phản hồi hợp lệ trong **4 giờ làm việc** từ khi mở yêu cầu; ca giả định từ 09:00–17:00 |
| Phân công/đáp ứng | Kỹ thuật viên nhận việc 10:00, **phản hồi được ghi nhận 10:30** |
| Hoàn thành công việc | 15:00 cùng ngày; người phụ trách xác nhận công việc |
| Lao động | 3 giờ tính phí × **0,7 triệu đồng/giờ** |
| Phụ tùng | 2 linh kiện SP-D01 × **0,6 triệu đồng/chiếc** giá bán; giá vốn **0,4 triệu đồng/chiếc** |
| Chi phí lao động nội bộ giả định | 3 giờ × **0,3 triệu đồng/giờ** |
| Thuế | Bỏ qua trong phép tính mẫu; khi triển khai thật phải xử lý theo chính sách hợp lệ |

### 8.2. Script thực hiện

1. Tạo hợp đồng, nhóm service, lịch làm việc, SLA response, bảng giá lao động và vật tư; xác nhận nguồn thời gian.
2. Tạo SR-D01 lúc 09:00, liên kết khách, tài sản (nếu có), mức ưu tiên và entitlement; tạo order dịch vụ tương ứng.
3. Phân kỹ thuật viên lúc 10:00, ghi nhận **phản hồi hợp lệ 10:30**. Hệ thống phải đo đúng mốc SLA chứ không tự coi thời gian phân công là phản hồi.
4. Ghi nhận thời gian làm việc **3 giờ** có người duyệt; nếu nội bộ ghi thêm thời gian chờ/di chuyển, phải thể hiện có được tính phí hay không theo hợp đồng.
5. Xuất **2 SP-D01** từ kho phục vụ; kiểm tra tồn, giá vốn, serial/lot của phụ tùng nếu thuộc phạm vi, liên kết tới SO-SVC-D01.
6. Kết thúc công việc lúc 15:00, người có thẩm quyền nghiệm thu; chỉ khi đạt điều kiện hợp đồng mới tiến hành tạo yêu cầu lập hóa đơn.
7. Lập hóa đơn tính phí lao động + vật tư, kiểm tra giá, chiết khấu, thuế nếu áp dụng và công nợ.
8. Tra báo cáo theo service order: mở, phản hồi, hoàn thành, lao động thực tế, vật tư, doanh thu, chi phí, SLA và lịch sử khách hàng.
9. Thử người không có quyền tự duyệt giờ công hoặc sửa bảng giá/hợp đồng đã hiệu lực; phải bị chặn có log.

### 8.3. Kết quả định lượng kỳ vọng

- **SLA phản hồi:** từ 09:00 đến 10:30 là **1,5 giờ làm việc**, nhỏ hơn 4 giờ → **Pass** đối với SLA *phản hồi* của yêu cầu này. Không suy ra SLA *khắc phục hoàn toàn* cũng Pass vì chưa có ngưỡng giải quyết.
- **Doanh thu lao động:** 3 × 0,7 = **2,1 triệu đồng**.
- **Doanh thu vật tư:** 2 × 0,6 = **1,2 triệu đồng**.
- **Tổng doanh thu trước thuế:** **3,3 triệu đồng**.
- **Chi phí lao động nội bộ giả định:** 3 × 0,3 = **0,9 triệu đồng**.
- **Giá vốn vật tư:** 2 × 0,4 = **0,8 triệu đồng**.
- **Tổng chi phí trực tiếp trong ca:** **1,7 triệu đồng**.
- **Lãi gộp trực tiếp giả định:** 3,3 − 1,7 = **1,6 triệu đồng**, chưa phân bổ chi phí chung và không phải lợi nhuận kế toán đầy đủ.

ERP phải nối được dữ liệu **SR-D01 → service order → time sheet/material issue → service confirmation → invoice → AR/GL** theo phạm vi đã định; kiểm tra trạng thái hóa đơn được sinh đúng một lần.

### 8.4. Thử nghiệm ngoại lệ

| Tình huống | Điều cần xác minh |
|---|---|
| Thay đổi lịch và nhận việc trễ | SLA phản hồi đo theo lịch làm việc, mức ưu tiên và điều khoản hợp đồng, không tự reset bằng cách giao lại việc. |
| Ghi giờ công thiếu phê duyệt | Hệ thống không tính phí/ghi nhận hoàn tất trái quy tắc; có workflow xử lý. |
| Dùng vật tư chưa xuất kho | Đối soát tồn vật tư và giá vốn với hồ sơ service, tránh tồn âm. |
| Công việc bảo hành miễn phí | Loại hợp đồng/entitlement phải điều khiển chính sách tính phí và phân bổ chi phí. |
| Kỹ thuật viên sửa số giờ sau khi hóa đơn đã phát hành | Phải có quy trình điều chỉnh hợp lệ và audit, không âm thầm thay số. |
| Hủy service order đang có vật tư đã xuất | Có quy trình hoàn/trả vật tư, bút toán theo chính sách và kết luận người phê duyệt. |
| Offline field service | Dữ liệu đồng bộ lại không trùng time entry, material issue hay invoice; thời điểm sự kiện phải tin cậy. |
| Phân tích SLA theo khu vực/kỹ thuật viên | Phân quyền và cách tính business hours/time zone nhất quán. |

**Gap thường gặp:** một module ticket quản lý SLA tốt nhưng không liên kết đến vật tư, chi phí, hóa đơn và GL có thể chỉ là *partial fit* cho dịch vụ tính phí end-to-end.

## 9. Bộ ma trận yêu cầu theo ngành và điều kiện loại trừ

### 9.1. Viết yêu cầu có thể kiểm chứng

Một hàng yêu cầu tối thiểu cần: **ID, luồng, lý do nghiệp vụ, mức ưu tiên/gate, dữ liệu đầu vào, thao tác, expected result, chủ yêu cầu, bằng chứng, cách đạt, trạng thái kiểm chứng và rủi ro**.

| ID | Ngành/nhánh | Yêu cầu kiểm chứng | Gate minh họa nếu được phê duyệt |
|---|---|---|---|
| LOT-01 | Phân phối có hạn dùng | Tồn theo lot và hạn; xuất FEFO theo điều kiện hiệu lực | Không để giao lô đã quá hạn hoặc bị block theo chính sách. |
| LOT-02 | Truy xuất/thu hồi | Truy ngược 100% giao dịch xuất thuộc lot cần thu hồi trong phạm vi dữ liệu kiểm thử | Không mất quan hệ lô–khách hàng khi chuyển kho/đóng gói. |
| SER-01 | Thiết bị serial | Serial duy nhất ở mọi giao dịch nhận/giao; ngăn giao trùng đồng thời | Không phát sinh hai giao hàng cùng serial đang có hiệu lực. |
| SER-02 | Bảo hành/RMA | Lịch sử serial xuyên giao, trả, kiểm tra và xử lý | Không đưa serial chờ kiểm định thành available. |
| QLT-01 | Kiểm soát QC | Hold toàn lot không đạt; kết quả kiểm nghiệm có truy vết | Không thể xuất/tiêu thụ đối tượng chưa release nếu chính sách cấm. |
| QLT-02 | Quyền và log | Chỉ người được ủy quyền thực hiện disposition, sửa kết quả có audit | Không được bypass phê duyệt bằng UI hoặc API. |
| SVC-01 | Dịch vụ hiện trường | SLA phản hồi đo theo mốc, lịch và hợp đồng xác định | Không đánh dấu Pass SLA sai thời điểm. |
| SVC-02 | Dịch vụ tính phí | Hours/materials có nguồn, giá, chi phí và liên kết invoice | Không lập hóa đơn trùng hoặc tính phí việc thuộc entitlement miễn phí. |
| INT-01 | Mọi nhánh | Tích hợp từ WMS/MES/POS/field app không bỏ qua kiểm soát ngành | Giao dịch lặp không gây trùng hoặc mất số. |
| AUD-01 | Mọi nhánh | Truy vết đầy đủ nguồn, trạng thái, phê duyệt và người thực hiện | Không mất audit log các thao tác trọng yếu. |

Các gate trong bảng **chỉ là ví dụ**. Doanh nghiệp phải tự quyết định gate theo rủi ro, chính sách và yêu cầu ngành. Không tự mở rộng gate sau khi đã xem điểm một ứng viên để hợp thức hóa việc ưu tiên ứng viên khác.

### 9.2. Không gán trọng số như nhau cho mọi ngành

Trước khi đánh giá, chọn nhóm tiêu chí phù hợp, phân bố trọng số theo tổn thất nếu lỗi xảy ra và chi phí vận hành. Một doanh nghiệp thực phẩm có thể coi thu hồi lot là gate; công ty bảo trì không quản lý hàng có hạn dùng có thể không cần thử LOT-01. Với **Not applicable**, ghi lý do và phê duyệt phạm vi, rồi chuẩn hóa lại trọng số cho các tiêu chí còn lại **trước khi chấm**, không tái phân bổ theo điểm nhà cung cấp.

## 10. Chấm điểm fit-gap và so sánh nền tảng

### 10.1. Thang điểm 0–5 gắn bằng chứng

| Điểm | Mức đáp ứng | Bằng chứng tối thiểu cần xem |
|---:|---|---|
| 0 | Không đáp ứng; đã thử và thất bại hoặc không có khả năng phù hợp | Test report Fail, không có phương án khả thi. |
| 1 | Khoảng trống lớn, giải pháp không hỗ trợ đáng kể hoặc cần sửa lõi nhiều | Phác thảo giải pháp chưa chứng minh và đánh giá tác động. |
| 2 | Chỉ đáp ứng một phần; workaround/cấu hình phức tạp, rủi ro cao | Demo partial và danh mục gap; có bước chưa chạy được. |
| 3 | Đạt luồng chính nhờ cấu hình/mở rộng được hỗ trợ, còn giới hạn đáng quản lý | Demo/PoC đạt phạm vi chính, có estimate và test còn mở. |
| 4 | Đạt hầu hết kịch bản và ngoại lệ bằng tính năng chuẩn hoặc cấu hình hợp lệ | Biên bản kiểm thử, mô tả cấu hình và bằng chứng đối soát. |
| 5 | Đáp ứng đầy đủ phạm vi và ngoại lệ trọng yếu, có bằng chứng trên cấu hình đại diện | Test/PoC tích hợp, kiểm soát quyền và báo cáo có thể lặp lại. |

**Điểm số không thay thế trạng thái bằng chứng.** Nếu một mục chưa kiểm chứng, dùng **Pending** và quyết định kế hoạch xác minh; không tự chấm 5 vì quảng cáo, không tự chấm 0 vì chưa có môi trường. Nếu một mục là **gate** và đang Pending thì ứng viên chưa được coi là đủ điều kiện kết luận cuối cùng.

### 10.2. Ví dụ cơ cấu điểm kỹ thuật trong lab

Giả sử một doanh nghiệp đã xác định tất cả hạng mục trọng số dưới đây đều phù hợp và hội đồng duyệt trước vòng PoC:

| Nhóm | Trọng số | Nội dung minh họa |
|---|---:|---|
| **Fit nghiệp vụ theo ngành** | 40% | Test case lot/serial/QC/service **trong phạm vi thật sự áp dụng**, kịch bản ngoại lệ. |
| **Dữ liệu và tích hợp** | 25% | Mapping, truy vết, WMS/MES/POS/field app, idempotency, export/migration. |
| **Kiểm soát và audit** | 20% | Trạng thái hold, duyệt, quyền, SoD, lịch sử không sửa âm thầm. |
| **Vận hành và NFR** | 15% | Quan sát hệ thống, hiệu năng đại diện, xử lý lỗi, nâng cấp và hỗ trợ. |
| **Tổng** | **100%** | Chỉ xếp hạng các ứng viên đã Pass mọi gate bắt buộc. |

Với điểm nhóm \(s_i\) trong thang 0–5 và trọng số \(w_i\) tính bằng phần trăm:

\[
\text{Điểm kỹ thuật (0–100)}=\sum_i w_i\times\frac{s_i}{5}
\]

**Ví dụ kết quả giả định từ bài thực nghiệm của hai ERP không nêu tên:**

| Nhóm | Trọng số | A (0–5) | B (0–5) |
|---|---:|---:|---:|
| Fit theo ngành | 40% | 4 | 3 |
| Dữ liệu và tích hợp | 25% | 3 | 4 |
| Kiểm soát và audit | 20% | 5 | 3 |
| Vận hành/NFR | 15% | 3 | 4 |

- **A:** \(40\times4/5+25\times3/5+20\times5/5+15\times3/5=32+15+20+9=76/100\).
- **B:** \(40\times3/5+25\times4/5+20\times3/5+15\times4/5=24+20+12+12=68/100\).

**Nếu cả A và B đều Pass các gate:** A đứng trên B theo bộ trọng số đã duyệt. Nhưng **nếu A Fail gate không được xuất lot QC bị hold**, A vẫn **không đủ điều kiện**, dù đạt 76 điểm. B chỉ đủ điều kiện nếu cũng Pass các gate áp dụng; điểm cao không bù được kiểm soát bắt buộc bị lỗi.

### 10.3. Chấm theo kết quả nghiệp vụ, không theo mỹ thuật demo

Trong buổi đối chứng, nên chấm ít nhất ba lớp:

1. **Functional outcome:** dữ liệu và trạng thái cuối đúng, ngoại lệ xử lý đúng.
2. **Control outcome:** điều bị cấm có thực sự bị chặn không, audit log đủ không, SoD áp dụng ở cả UI/API không.
3. **Operational outcome:** cách xử lý lỗi, đối soát, reset, export, nâng cấp, tải dự kiến có khả thi và được hỗ trợ không.

Một sản phẩm có giao diện nhanh nhưng chỉ tạo **cảnh báo** khi xuất lot bị thu hồi sẽ không tương đương sản phẩm **chặn cứng** nếu yêu cầu đã xác định phải chặn. Cần ghi rõ tính chất kiểm soát trong bảng gap.

## 11. Biến kết quả lab thành bảng fit–gap có thể ký xác nhận

Mẫu ghi nhận từng dòng:

| Trường | Ý nghĩa |
|---|---|
| Requirement ID / test ID | Liên kết từ tiêu chí ngành đến kịch bản đã chạy. |
| Điều kiện môi trường | Sản phẩm, phiên bản, add-on, quyền, dữ liệu baseline và cấu hình. |
| Expected / actual | Kỳ vọng định lượng hoặc trạng thái; kết quả thực có log/chứng cứ. |
| Phân loại fit–gap | Standard, configuration, extension, partial, workaround, gap hoặc Pending. |
| Mức ưu tiên/gate | Mức độ ảnh hưởng khi thiếu, tác động pháp lý/chất lượng/khách hàng nếu có. |
| Rủi ro và kiểm soát bù | Điều có thể lỗi tại go-live, tần suất, mức tác động, phương án. |
| Công sức và phụ thuộc | Cấu hình, tích hợp, phát triển, giấy phép, dữ liệu, người dùng, lịch. |
| Nguồn chứng cứ | ID screenshot/log/API/report, người quan sát, ngày, dữ liệu ẩn danh. |
| Chủ xử lý và hạn | Nhà cung cấp, IT, process owner, QC/QA, PM tùy nội dung. |
| Quyết định | Chấp nhận, PoC lại, sửa phạm vi, loại ứng viên hoặc đưa vào hợp đồng; người phê duyệt. |

### 11.1. Ví dụ điền ba finding

| Finding | Quan sát giả định | Đề xuất ghi trong fit–gap |
|---|---|---|
| **FG-LOT-04** | UI chặn giao lot Blocked nhưng API giao nhận vẫn nhận giao dịch hợp lệ và cập nhật đã xuất | **Gap trọng yếu.** Chưa Pass gate; yêu cầu chứng minh kiểm soát ở API/back-end, chạy lại negative test và đối soát. |
| **FG-SER-02** | Chứng từ giao có serial, nhưng RMA không liên kết ngược serial và hóa đơn | **Partial fit.** Xác định cần cấu hình hay extension; ước lượng migration lịch sử, test bảo hành và audit. |
| **FG-SVC-05** | Ticket và SLA đạt; thời gian công, vật tư và hóa đơn chỉ liên kết nhờ Excel | **Workaround/partial fit.** Phân tích lỗi nhập lại, cost leakage, công sức vận hành; PoC E2E trước quyết định. |

Tài liệu phải ghi trung lập **đã nhìn thấy gì**, không vội khẳng định tính năng không tồn tại trong toàn bộ sản phẩm khi chỉ thiếu cấu hình hoặc chưa được nhà cung cấp kích hoạt. Ngược lại, không bỏ qua lỗi chỉ vì bên cung cấp hứa “sẽ xử lý sau”.

### 11.2. Nợ triển khai ẩn sau một “fit có điều kiện”

Khi nhà cung cấp đề xuất “cấu hình thêm”, “có module”, “đã làm cho khách khác”, cần hỏi:

- Có cần license riêng, gói dịch vụ hoặc quyền API ngoài phạm vi chào giá không?
- Có phải thay đổi quy trình bắt buộc, master data, số chứng từ hay phân quyền hiện hữu?
- Kịch bản đã chạy trên **cùng phiên bản triển khai** chưa, bằng chứng tương thích nâng cấp là gì?
- Ai chịu trách nhiệm sửa lỗi, bảo trì, monitoring và SLA khi module mở rộng gặp sự cố?
- Có cần làm sạch, di chuyển và đối soát lịch sử lot/serial/inspection/service từ hệ thống cũ?
- Nếu PoC không đạt trước mốc thiết kế/go-live, phương án thay thế và người quyết định là ai?

Khi chưa có câu trả lời, giữ mục **Pending evidence** hoặc **risk accepted with conditions** theo thẩm quyền; không quy đổi cam kết miệng thành Pass.

## 12. Kiểm chứng liên hệ với tích hợp, dữ liệu và phân quyền

### 12.1. Khi hệ thống vệ tinh là nguồn nghiệp vụ

| Tích hợp | Thất bại có thể xảy ra | Bài thử cần có |
|---|---|---|
| WMS → ERP: lô và xuất kho | WMS giao lot đã bị block trong ERP do trạng thái đồng bộ chậm | Đồng bộ hold/release, thử trạng thái cập nhật trễ, từ chối giao và hòa giải trạng thái. |
| POS/OMS → ERP: đơn hàng và serial | Trùng serial khi hai đơn cùng được xử lý | Chạy hai giao đồng thời, kiểm tra khóa/reservation và hành vi rollback. |
| MES/LIMS → ERP: kết quả QC | Kết quả chưa duyệt bị hiểu là Accepted | Gửi pending/fail/pass; xác nhận mapping trạng thái và người có quyền release. |
| Field service app → ERP | Ghi giờ offline gửi lặp, xuất vật tư hai lần, hóa đơn trùng | Idempotency theo time entry/material issue và đối soát service order. |
| ERP → BI/Finance | Báo cáo bỏ qua lot/serial, disposition hoặc chi phí dịch vụ | Kiểm tra data lineage, kỳ, filter và số liệu nghiệp vụ–GL. |

**Thông điệp nhận thành công không đồng nghĩa giao dịch nghiệp vụ đã hoàn tất.** Phải xác minh status end-to-end, log lỗi, hàng đợi retry, cơ chế chống trùng và kết quả đối soát sau khi khôi phục kết nối.

### 12.2. Kiểm tra số liệu chuyển đổi (migration) theo biến thể

| Biến thể | Dữ liệu cần cân nhắc chuyển | Đối soát trước go-live |
|---|---|---|
| Lot | Lot ID, SKU, nhà cung cấp, hạn dùng, kho/vị trí, trạng thái, số lượng, liên kết nhập/xuất còn cần thiết | Tổng tồn theo lot/vị trí/trạng thái = nguồn được xác nhận; không biến hàng block thành available. |
| Serial | Serial, SKU, vị trí/chủ sở hữu, trạng thái, giao/nhận/RMA, bảo hành và lịch sử bắt buộc | Mỗi serial không trùng trong phạm vi uniqueness, số lượng theo trạng thái khớp nguồn. |
| Quality | Inspection, kết quả, disposition, NCR, hold/release, chứng thư có hiệu lực | Những đối tượng đang hold vẫn hold sau cutover; người ký và chứng cứ giữ được theo phạm vi. |
| Service | Service order đang mở, hợp đồng/entitlement, lịch, time entry, vật tư, chi phí, hóa đơn chưa lập | Số order theo trạng thái, giờ công, vật tư, giá trị chi phí và khoản chưa thanh toán khớp. |

Chính sách lưu lịch sử và yêu cầu pháp lý quyết định **dữ liệu nào phải chuyển vào ERP mới**, **dữ liệu nào có thể lưu kho tra cứu** và cần truy cập bao lâu. Không nhất thiết chuyển mọi log lịch sử nếu không phục vụ mục đích đã được chấp thuận; ngược lại không được bỏ dữ liệu cần cho thu hồi sản phẩm, bảo hành, kiểm toán hoặc tranh chấp.

### 12.3. Ma trận quyền và test âm tính

| Vai trò | Quyền thông thường trong ví dụ | Negative test |
|---|---|---|
| Nhân viên kho | Nhập/xuất theo trạng thái hợp lệ | Không bỏ hold QC, không giao lot bị block. |
| QC inspector | Ghi kết quả theo phạm vi | Không tự release nếu chính sách yêu cầu QC manager duyệt. |
| QC manager | Phê duyệt disposition theo quyền | Không sửa ngược log hay bỏ bắt buộc chứng cứ. |
| Nhân viên bán | Đặt đơn và chọn giao theo quyền | Không giao serial thuộc khách khác hoặc đang RMA. |
| Kỹ thuật viên dịch vụ | Ghi nhận công việc, giờ và vật tư | Không sửa bảng giá hợp đồng hoặc tự duyệt thời gian nếu cấm. |
| Kế toán | Lập/duyệt hóa đơn theo ma trận SoD | Không tạo hóa đơn trùng từ cùng order đã chốt. |
| Admin cấu hình | Quản trị quyền/cấu hình có phê duyệt | Không được âm thầm thay trạng thái nghiệp vụ trọng yếu nếu chính sách cấm. |

Thử với tài khoản thật của **vai trò kiểm thử**, không dùng admin để thay thế tất cả. Nếu có cơ chế bypass vì khẩn cấp, nó phải được thiết kế, phê duyệt, ghi log và đánh giá theo quy tắc kiểm soát.

## 13. Mẫu báo cáo lab và quyết định

Một kết luận ngắn gọn phải cho phép hội đồng hoặc nhóm triển khai trả lời **“mô hình ngành nào được chứng minh, rủi ro nào chưa đóng, và bước tiếp theo là gì?”**

**Trang tổng hợp gợi ý:**

| Thành phần | Cần trình bày |
|---|---|
| Đối tượng và phạm vi | Ngành/biến thể được chọn, lý do, hệ thống vệ tinh và dữ liệu đại diện. |
| Ứng viên và phiên bản | ERP, deployment, add-on, phạm vi license, môi trường thử. |
| Kết quả gate | Pass/Fail/Pending theo từng gate; tình trạng chứng cứ. |
| Kết quả testcase | Tổng planned/executed, Pass/Fail/Blocked/Not run và lỗi trọng yếu. |
| Điểm kỹ thuật | Điểm từng nhóm, trọng số, công thức và người chốt. |
| Fit–gap chủ yếu | Top gap ảnh hưởng go-live, dữ liệu, quyền, giá trị tài chính và vận hành. |
| Ước lượng xử lý | Cấu hình, extension, tích hợp, change management, chi phí, lịch và rủi ro nâng cấp. |
| Kiểm chứng bổ sung | PoC còn cần, expected results, deadline và owner. |
| Quyết định | Chọn có điều kiện, chưa kết luận, yêu cầu PoC lại hoặc loại theo gate; thẩm quyền ký. |

### 13.1. Checklist yêu cầu bản demo/PoC bàn giao

- Kịch bản đã duyệt và phiên bản script có thể lặp lại.
- Danh mục master data, initial state, reset procedure và dữ liệu đầu vào được phép sử dụng.
- Ảnh chụp/video/log liên kết với testcase, không chỉ tập slide.
- Trích xuất tồn theo lot, serial, quality status; service ledger/time/cost/billing theo nhánh.
- Trạng thái/phản hồi của test âm tính; bằng chứng kiểm soát tại API nếu có.
- Danh mục cấu hình và add-on ảnh hưởng đến tính năng, giới hạn gói cung cấp.
- Biên bản đối soát expected–actual, test defect và phân tích nguyên nhân.
- Danh sách open item và phạm vi chưa được kiểm chứng.
- Người đại diện nghiệp vụ, QA và kỹ thuật xác nhận; ngày/giờ và hệ thống chạy thử.

Việc chấp thuận một lab có nghĩa **đã chứng minh phạm vi test này**. Không đồng nghĩa sản phẩm đã đạt toàn bộ NFR, tuân thủ ngành hay có thể đưa thẳng vào sản xuất khi chưa kiểm thử tích hợp, hiệu năng, phục hồi và dữ liệu thật theo quy định.

## 14. Tình huống thực hành và tự đối chiếu

**Tình huống học tập độc lập:** một doanh nghiệp thiết bị đang so sánh ERP X và ERP Y cho **quản lý serial + bảo hành**. Trong phạm vi quyết định, hai gate đã được duyệt: (G1) không thể giao cùng một serial đang có hiệu lực hai lần; (G2) serial trả về chưa kiểm định không được bán tiếp. Đội lab sử dụng 5 serial mới, giao 3, nhận RMA một thiết bị trong số đã giao, rồi thử giao trùng.

Kết quả quan sát đã xác minh:

| Kịch bản | ERP X | ERP Y |
|---|---|---|
| Nhập 5 serial riêng | Pass | Pass |
| Giao 3 serial, tồn còn 2 | Pass | Pass |
| Thử giao lặp một serial đã giao | **Fail**: vẫn tạo được phiếu xuất thứ hai | Pass: chặn và ghi log |
| Nhận RMA 1 serial, giữ chờ kiểm tra | Pass | Pass |
| Thử bán lại serial RMA chưa release | Pass: chặn | Pass: chặn |
| Truy ngược serial → phiếu giao → khách hàng → RMA | Pass, nhưng export cần phát triển thêm | Pass bằng cấu hình hỗ trợ |

**Câu hỏi:**

1. Sau khi giao 3 và nhận RMA 1, có bao nhiêu thiết bị **ở kho vật lý**, bao nhiêu **khả dụng**, bao nhiêu **còn ở khách**? Không coi phiếu xuất trùng sai của X là giao dịch thực được chấp nhận.
2. ERP X có được xem là ứng viên đủ điều kiện nếu có tổng điểm kỹ thuật 90/100, ERP Y đạt 79/100 không?
3. Ghi một finding fit–gap cho X và ba điều kiện PoC lại trước khi chấp nhận giải pháp khắc phục.
4. Với Y, “export cần cấu hình” hay “đã chứng minh sử dụng được” ảnh hưởng đến phân loại fit như thế nào? Cần ghi thêm thông tin gì trước khi chốt?

### 14.1. Gợi ý đáp án

1. Nhập **5**; giao **3**; còn **2** chưa bán; nhận về **1** theo RMA. Vật lý tại kho = **3** (2 chưa bán + 1 chờ kiểm tra). Khả dụng = **2**; đang ở khách = **2**; kiểm tra tổng **2 + 1 + 2 = 5** serial theo trạng thái. Dữ liệu sai do giao trùng trên ERP X là **lỗi kiểm soát**, phải phân tích tác động và xử lý theo test, không cộng thành giao hàng hợp lệ.
2. **Không.** G1 là gate; X Fail dù tổng điểm cao. Y chỉ đủ điều kiện khi còn các gate khác thuộc phạm vi cũng được xác minh Pass. Không cộng điểm để bù lỗi phát sinh giao trùng.
3. Ví dụ finding: “FG-SER-G1 — ERP X cho phép serial đã giao được xuất thêm qua một giao dịch mới; kết quả thực tế trái quy tắc uniqueness, rủi ro giao trùng và sai vòng đời tài sản.” Trước khi chấp nhận cần (i) cơ chế kiểm soát được hỗ trợ và phạm vi license/cấu hình rõ; (ii) chạy lại theo UI và API trong trạng thái trùng, kể cả giao đồng thời; (iii) đối soát tồn, lịch sử serial và log sau retry, có xác nhận của process owner và QA. Có thể bổ sung test quyền, hiệu năng, nâng cấp theo rủi ro.
4. Với Y, điều đã chứng minh là **trace qua chứng từ và RMA**; nếu export cần cấu hình, phải ghi “fit qua configuration” chỉ sau khi chạy và xác minh export trên phiên bản được chọn. Nếu chưa chạy export thì hạng mục export là **Pending evidence**, không mặc nhiên nâng thành full fit. Ghi cấu hình, quyền xuất, trường dữ liệu, định dạng, số lượng tối đa, chi phí và người hỗ trợ.

**Không cộng dồn số liệu của bài tập này với nhánh serial B:** đây là một ca độc lập để kiểm tra khả năng phân tích finding và gate.

## 15. Lỗi phổ biến và hướng khắc phục

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Dùng demo chuẩn của nhà cung cấp thay cho script ngành | Không thấy ngoại lệ lot/serial/QC/service | Định nghĩa dữ liệu, expected results và negative test trước demo. |
| Chọn module theo tên “Quality” hoặc “Service” | Tính năng rời rạc, không nối được giao–kho–kế toán | PoC theo luồng đầu-cuối và dấu vết chứng từ. |
| Chỉ thử đường thành công | Không biết hệ thống có chặn hàng hold, giao trùng hay hóa đơn trùng | Thử deny, race condition, retry, mất kết nối và quyền. |
| Coi tồn vật lý bằng tồn available | Có thể giao lô bị cách ly hoặc serial chờ kiểm tra | Đối soát tồn theo trạng thái và khả năng sử dụng. |
| Đánh đồng mẫu lỗi với toàn lô lỗi | Đưa ra kết luận chất lượng sai ngoài kế hoạch lấy mẫu | Theo policy disposition: sample count khác với quantity held. |
| Chấm Pending như Pass | Điểm số cao giả tạo, rủi ro triển khai ẩn | Gắn trạng thái bằng chứng và đóng PoC trước quyết định gate. |
| Gộp ca độc lập để tính tổng kho/doanh thu | Kết quả không thể tái lập và đối soát sai | Reset dữ liệu, giữ mỗi nhánh một fixture và một bảng kiểm riêng. |
| Bỏ qua custom/license/add-on | Phát sinh chi phí, trễ tiến độ, khó nâng cấp | Ghi cách đạt fit, phụ thuộc và điều kiện hợp đồng. |
| Chỉ lấy kết quả từ UI | API và tích hợp có thể bỏ qua kiểm soát | Xác minh cùng business rule tại hệ thống nguồn và đích. |
| Bỏ qua dữ liệu lịch sử | Không truy được thu hồi, bảo hành hoặc open service sau cutover | Xác định lịch sử cần chuyển/tra cứu, mock migration và đối soát. |
| Không ghi người chốt và bằng chứng | Khó kiểm toán, tranh cãi điểm sau demo | Giữ biên bản testcase, phiên bản, owner và log quyết định. |

## 16. Checklist hoàn thành lab fit-gap theo ngành

- [ ] Biến thể phù hợp đã được chọn từ phạm vi dự án và process owner xác nhận nhu cầu.
- [ ] Các yêu cầu bắt buộc, mức ưu tiên, trọng số và tiêu chí nghiệm thu được chốt trước khi chấm.
- [ ] Kịch bản đối chứng dùng cùng baseline, phiên bản, dữ liệu và cơ hội chuẩn bị cho các ứng viên.
- [ ] Các nhánh lot/serial/quality/service được chạy riêng hoặc kết hợp có chủ đích nếu yêu cầu thực tế; dữ liệu được reset đúng.
- [ ] Lot: FEFO/hạn dùng, truy xuất, cách ly, thu hồi, tồn vật lý và tồn khả dụng được đối soát.
- [ ] Serial: tính duy nhất, trạng thái theo vòng đời, khách đang giữ, RMA và chặn giao trùng được thử.
- [ ] Quality: sampling policy, hold/release, NCR, quyền phê duyệt và chặn xuất không đạt được kiểm chứng.
- [ ] Service: SLA đo đúng mốc, giờ công/vật tư, chi phí, hóa đơn và lịch sử hợp đồng được đối soát.
- [ ] Có negative test và evidence cho UI, API/tích hợp khi thuộc phạm vi.
- [ ] Fit–gap ghi rõ native/configuration/extension/workaround/partial/gap/Pending với bằng chứng và chi phí/rủi ro.
- [ ] Không dùng điểm tổng để bỏ qua gate Fail/Pending; ghi rõ ai có thẩm quyền chốt.
- [ ] Test report có expected/actual, version, user role, log, owner và retest khi khắc phục.
- [ ] Nhu cầu dữ liệu cũ và phương án chuyển đổi theo lot/serial/QC/service được phân tích cùng data lead.
- [ ] Điều kiện hợp đồng, bảo trì/nâng cấp và công sức hỗ trợ sau go-live được ghi cho các fit có điều kiện.
- [ ] Kết quả lab được đưa vào backlog thiết kế, SIT/UAT, cutover và điều kiện nghiệm thu triển khai.

**Kết luận:** Kiểm chứng fit-gap theo ngành đòi hỏi **chạy được kịch bản thật, chặn được nghiệp vụ sai và giải thích được dữ liệu sau mỗi bước**. Lot, serial, chất lượng và dịch vụ không chỉ là nhãn module; chúng tạo yêu cầu khác nhau về trạng thái, truy vết, quyền, tích hợp và báo cáo. Một bộ lab có dữ liệu rõ, test âm tính, đối soát và hồ sơ chứng cứ sẽ giúp chọn nền tảng ERP đáng tin cậy hơn, đồng thời giảm rủi ro phát sinh khi cấu hình, chuyển đổi, kiểm thử và vận hành.
